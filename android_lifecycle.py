"""
Shared Android lifecycle, audio-focus/ducking, and edge-gesture guard helper
for pygame-ce Android games.

Works safely on both desktop and Android:
- Handles SDL2 lifecycle events (background/foreground, focus lost/gained,
  low memory, terminating).
- Optionally hooks Android's AudioManager.OnAudioFocusChangeListener via
  pyjnius (when available) so incoming calls, navigation prompts, and other
  media apps pause, mute, or duck game audio based on priority.
- Keeps AudioManager callbacks thread-safe by applying mixer state changes
  only on the main SDL thread via pump_focus_events().
- Ignores touches inside the Android system gesture/navigation bar margins.
"""

import gc
import sys
import pygame


def is_back_event(event):
    """Return True for Android Back / Escape key press."""
    if event.type != pygame.KEYDOWN:
        return False
    back_key = getattr(pygame, 'K_AC_BACK', None)
    return event.key == pygame.K_ESCAPE or (back_key is not None and event.key == back_key)


def is_edge_touch(event, bottom_margin=0.11, top_margin=0.04):
    """
    Return True if a FINGER* event lies inside the Android bottom navigation-bar
    swipe zone or top status-bar pull-down zone.
    """
    y = getattr(event, 'y', None)
    if y is None:
        return False
    return y >= (1.0 - bottom_margin) or y <= top_margin


def _collect_event_types(*names):
    return tuple(ev for ev in (getattr(pygame, n, None) for n in names) if ev is not None)


_BG_EVENTS = _collect_event_types('APP_WILLENTERBACKGROUND', 'APP_DIDENTERBACKGROUND')
_FG_EVENTS = _collect_event_types('APP_WILLENTERFOREGROUND', 'APP_DIDENTERFOREGROUND')
_FOCUS_LOST_EVENTS = _collect_event_types('WINDOWFOCUSLOST')
_FOCUS_GAINED_EVENTS = _collect_event_types('WINDOWFOCUSGAINED')
_LOW_MEM_EVENTS = _collect_event_types('APP_LOWMEMORY')
_TERMINATE_EVENTS = _collect_event_types('APP_TERMINATING')


# Android AudioManager constants
_AUDIOFOCUS_GAIN = 1
_AUDIOFOCUS_LOSS = -1
_AUDIOFOCUS_LOSS_TRANSIENT = -2
_AUDIOFOCUS_LOSS_TRANSIENT_CAN_DUCK = -3
_STREAM_MUSIC = 3
_AUDIOFOCUS_REQUEST_GRANTED = 1


class LifecycleManager:
    """Centralized pause/resume, audio-focus, ducking, and memory handler."""

    def __init__(self, has_audio=True, on_pause=None, on_resume=None,
                 on_low_memory=None, on_volume_scale=None, duck_level=0.25):
        self.has_audio = has_audio
        self.on_pause = on_pause
        self.on_resume = on_resume
        self.on_low_memory = on_low_memory
        self.on_volume_scale = on_volume_scale
        self.duck_level = duck_level

        self.in_background = False
        self.focus_lost = False
        self.audio_focus_paused = False
        self.audio_focus_muted = False
        self.audio_ducked = False
        self.user_paused = False
        self.terminating = False

        self.volume_scale = 1.0
        self._saved_music_vol = None
        self._paused_audio = False
        self._pending_focus = None

        self._audio_manager = None
        self._focus_listener = None
        self._focus_request = None
        self._has_jnius = False

        if self.has_audio:
            self._init_android_audio_focus()

    @property
    def paused(self):
        return self.in_background or self.focus_lost or self.audio_focus_paused or self.user_paused

    def _init_android_audio_focus(self):
        """Register Android AudioManager focus listener when running with pyjnius."""
        try:
            from jnius import autoclass, PythonJavaClass, java_method
        except Exception:
            return

        try:
            PythonActivity = autoclass('org.kivy.android.PythonActivity')
            activity = PythonActivity.mActivity
            if activity is None:
                return
            Context = autoclass('android.content.Context')
            self._audio_manager = activity.getSystemService(Context.AUDIO_SERVICE)
            if self._audio_manager is None:
                return

            manager_ref = self

            class _FocusListener(PythonJavaClass):
                __javainterfaces__ = ['android/media/AudioManager$OnAudioFocusChangeListener']
                __javacontext__ = 'app'

                @java_method('(I)V')
                def onAudioFocusChange(self, focus_change):
                    # Defer mixer mutations to the main SDL thread
                    manager_ref._pending_focus = int(focus_change)

            self._focus_listener = _FocusListener()
            self._has_jnius = True
            self.request_audio_focus()
        except Exception as e:
            print(f"[LIFECYCLE] AudioManager focus unavailable: {e}")
            self._audio_manager = None
            self._focus_listener = None

    def request_audio_focus(self):
        """Request transient-aware media audio focus on Android."""
        if not self._has_jnius or self._audio_manager is None or self._focus_listener is None:
            return
        try:
            # Modern API 26+ AudioFocusRequest when available; fallback to legacy API
            try:
                from jnius import autoclass
                BuildVersion = autoclass('android.os.Build$VERSION')
                if BuildVersion.SDK_INT >= 26:
                    Builder = autoclass('android.media.AudioFocusRequest$Builder')
                    AudioAttributesBuilder = autoclass('android.media.AudioAttributes$Builder')
                    AudioAttributes = autoclass('android.media.AudioAttributes')
                    attrs = (
                        AudioAttributesBuilder()
                        .setUsage(AudioAttributes.USAGE_GAME)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                        .build()
                    )
                    req = (
                        Builder(_AUDIOFOCUS_GAIN)
                        .setAudioAttributes(attrs)
                        .setAcceptsDelayedFocusGain(True)
                        .setWillPauseWhenDucked(False)
                        .setOnAudioFocusChangeListener(self._focus_listener)
                        .build()
                    )
                    self._focus_request = req
                    self._audio_manager.requestAudioFocus(req)
                    return
            except Exception:
                pass
            self._audio_manager.requestAudioFocus(
                self._focus_listener, _STREAM_MUSIC, _AUDIOFOCUS_GAIN
            )
        except Exception as e:
            print(f"[LIFECYCLE] requestAudioFocus failed: {e}")

    def abandon_audio_focus(self):
        """Release audio focus cleanly when quitting so other apps can resume."""
        if not self._has_jnius or self._audio_manager is None:
            return
        try:
            if self._focus_request is not None:
                self._audio_manager.abandonAudioFocusRequest(self._focus_request)
                self._focus_request = None
            elif self._focus_listener is not None:
                self._audio_manager.abandonAudioFocus(self._focus_listener)
        except Exception:
            pass

    def _mixer_ready(self):
        if not self.has_audio:
            return False
        try:
            return pygame.mixer.get_init() is not None
        except Exception:
            return False

    def _apply_audio_pause(self):
        if not self._mixer_ready() or self._paused_audio:
            return
        try:
            pygame.mixer.pause()
        except Exception:
            pass
        try:
            if pygame.mixer.music.get_busy():
                pygame.mixer.music.pause()
        except Exception:
            pass
        self._paused_audio = True

    def _apply_audio_resume(self):
        if not self._mixer_ready() or not self._paused_audio:
            return
        if self.paused or self.audio_focus_muted:
            return
        try:
            pygame.mixer.unpause()
        except Exception:
            pass
        try:
            pygame.mixer.music.unpause()
        except Exception:
            pass
        self._paused_audio = False

    def _set_volume_scale(self, scale):
        if abs(scale - self.volume_scale) < 0.001:
            return
        self.volume_scale = scale
        if self.on_volume_scale is not None:
            try:
                self.on_volume_scale(scale)
            except Exception:
                pass
        if not self._mixer_ready():
            return
        try:
            if self._saved_music_vol is None:
                self._saved_music_vol = pygame.mixer.music.get_volume()
            pygame.mixer.music.set_volume(max(0.0, min(1.0, self._saved_music_vol * scale)))
        except Exception:
            pass
        try:
            # Duck active channels gently without permanently losing base volume
            num_ch = pygame.mixer.get_num_channels()
            for i in range(num_ch):
                ch = pygame.mixer.Channel(i)
                if ch.get_busy():
                    ch.set_volume(scale)
        except Exception:
            pass

    def pump_focus_events(self):
        """Process any pending AudioManager focus change on the main SDL thread."""
        fc = self._pending_focus
        if fc is None:
            return
        self._pending_focus = None

        if fc == _AUDIOFOCUS_GAIN:
            self.audio_focus_paused = False
            self.audio_focus_muted = False
            self.audio_ducked = False
            self._set_volume_scale(1.0)
            self._apply_audio_resume()
            if not self.paused and self.on_resume:
                self.on_resume()
        elif fc == _AUDIOFOCUS_LOSS_TRANSIENT_CAN_DUCK:
            # Navigation prompt / notification chime: lower volume smoothly
            self.audio_ducked = True
            self._set_volume_scale(self.duck_level)
        elif fc == _AUDIOFOCUS_LOSS_TRANSIENT:
            # Incoming call / alarm / voice assistant: pause game & audio
            was_paused = self.paused
            self.audio_focus_paused = True
            self._apply_audio_pause()
            if not was_paused and self.on_pause:
                self.on_pause()
        elif fc == _AUDIOFOCUS_LOSS:
            # Another music/video app took permanent focus: mute/pause our audio
            self.audio_focus_muted = True
            self._set_volume_scale(0.0)
            self._apply_audio_pause()

    def handle_event(self, event):
        """
        Process a single pygame event for Android lifecycle transitions.
        Returns True if the event was consumed as a lifecycle event.
        """
        etype = event.type

        if etype in _BG_EVENTS:
            was_paused = self.paused
            self.in_background = True
            self._apply_audio_pause()
            if not was_paused and self.on_pause:
                self.on_pause()
            return True

        if etype in _FOCUS_LOST_EVENTS:
            was_paused = self.paused
            self.focus_lost = True
            self._apply_audio_pause()
            if not was_paused and self.on_pause:
                self.on_pause()
            return True

        if etype in _FG_EVENTS:
            was_paused = self.paused
            self.in_background = False
            self.focus_lost = False
            # Re-claim audio focus when returning to the foreground
            if not self.audio_focus_muted:
                self.request_audio_focus()
            if was_paused and not self.paused:
                self._apply_audio_resume()
                if self.on_resume:
                    self.on_resume()
            return True

        if etype in _FOCUS_GAINED_EVENTS:
            was_paused = self.paused
            self.focus_lost = False
            if not self.audio_focus_muted and not self.in_background:
                self.request_audio_focus()
            if was_paused and not self.paused:
                self._apply_audio_resume()
                if self.on_resume:
                    self.on_resume()
            return True

        if etype in _LOW_MEM_EVENTS:
            gc.collect()
            if self.on_low_memory:
                self.on_low_memory()
            return True

        if etype in _TERMINATE_EVENTS:
            self.terminating = True
            self._apply_audio_pause()
            self.abandon_audio_focus()
            if self.on_pause:
                self.on_pause()
            return True

        return False

    def shutdown(self):
        """Call before pygame.quit() to release audio focus cleanly."""
        self.abandon_audio_focus()

    def draw_pause_overlay(self, screen, title="PAUSED", subtitle="Tap to Resume"):
        """Draw a lightweight centered pause overlay compatible with any screen size."""
        w, h = screen.get_size()
        overlay = pygame.Surface((w, h), pygame.SRCALPHA, 32)
        overlay.fill((0, 0, 0, 155))
        screen.blit(overlay, (0, 0))

        title_sz = max(28, int(min(w, h) * 0.11))
        sub_sz = max(18, int(min(w, h) * 0.052))
        title_font = pygame.font.Font(None, title_sz)
        sub_font = pygame.font.Font(None, sub_sz)

        t_surf = title_font.render(title, True, (255, 255, 255))
        t_rect = t_surf.get_rect(center=(w // 2, int(h * 0.44)))
        screen.blit(t_surf, t_rect)

        if subtitle:
            s_surf = sub_font.render(subtitle, True, (220, 220, 220))
            s_rect = s_surf.get_rect(center=(w // 2, int(h * 0.56)))
            screen.blit(s_surf, s_rect)

    def wait_if_paused(self, screen, clock, redraw_fn=None, allow_tap_resume=False):
        """
        Block smoothly at low CPU (15 FPS) while backgrounded, unfocused, or paused.
        Returns 'quit' if app should exit, 'resumed' if resumed from pause, or None
        if the game wasn't paused.
        """
        self.pump_focus_events()
        if not self.paused:
            return None

        while self.paused and not self.terminating:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.shutdown()
                    return 'quit'
                if self.handle_event(event):
                    continue
                if allow_tap_resume and self.user_paused and not self.in_background and not self.focus_lost:
                    if event.type == pygame.FINGERUP and not is_edge_touch(event):
                        self.user_paused = False
                        self._apply_audio_resume()
                        if self.on_resume:
                            self.on_resume()
                    elif event.type == pygame.MOUSEBUTTONUP and not getattr(event, 'touch', False):
                        self.user_paused = False
                        self._apply_audio_resume()
                        if self.on_resume:
                            self.on_resume()

            self.pump_focus_events()

            if screen is not None and not self.in_background:
                try:
                    if redraw_fn is not None:
                        redraw_fn()
                    sub = "Tap to Resume" if (self.user_paused and allow_tap_resume) else "Waiting to resume..."
                    self.draw_pause_overlay(screen, "PAUSED", sub)
                    pygame.display.flip()
                except Exception:
                    pass

            clock.tick(15)

        if self.terminating:
            return 'quit'

        # Reset clock so elapsed dt doesn't spike right after resuming
        clock.tick()
        return 'resumed'


def open_url(url):
    """
    Open an external URL reliably on both Android (Intent.ACTION_VIEW via pyjnius)
    and desktop (webbrowser.open). Never crashes the game if no browser handles it.
    """
    print(f"[LINK] Opening {url}")
    try:
        from jnius import autoclass
        Intent = autoclass('android.content.Intent')
        Uri = autoclass('android.net.Uri')
        PythonActivity = autoclass('org.kivy.android.PythonActivity')
        activity = PythonActivity.mActivity
        if activity is not None:
            intent = Intent(Intent.ACTION_VIEW, Uri.parse(url))
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            activity.startActivity(intent)
            return True
    except Exception as e:
        print(f"[LINK] Android Intent unavailable ({e}); trying webbrowser")
    try:
        import webbrowser
        return bool(webbrowser.open(url))
    except Exception as e:
        print(f"[LINK] webbrowser.open failed: {e}")
        return False
