import glob
import os
import shutil
from os.path import exists, join

from pythonforandroid.logger import info, shprint
from pythonforandroid.recipe import CompiledComponentsPythonRecipe
from pythonforandroid.toolchain import current_directory
import sh


class PygameCERecipe(CompiledComponentsPythonRecipe):
    """
    Custom recipe to build pygame-ce (Community Edition) with SDL2 on Android.
    Uses setup.py directly to bypass pygame-ce 2.5.7's meson-python pyproject.toml backend.
    """

    version = '2.5.7'
    url = 'https://files.pythonhosted.org/packages/e9/0d/bb6a6fdf1b227c0bb9a44437a70962a3854bcc541533c261e5021a5ee691/pygame_ce-{version}.tar.gz'

    site_packages_name = 'pygame'
    name = 'pygame-ce'

    depends = ['sdl2', 'sdl2_image', 'sdl2_mixer', 'sdl2_ttf', 'setuptools', 'jpeg', 'png']
    hostpython_prerequisites = ['Cython<3.2']
    call_hostpython_via_targetpython = False
    install_in_hostpython = False

    def prebuild_arch(self, arch):
        super().prebuild_arch(arch)
        with current_directory(self.get_build_dir(arch.arch)):
            # Disable x86 -mavx2 flag injection when cross-compiling from an x86_64 host for Android
            if exists('setup.py'):
                setup_py = open('setup.py', encoding='utf-8').read()
                patched = setup_py.replace(
                    '        should_use_avx2 = True',
                    '        should_use_avx2 = False',
                )
                if patched != setup_py:
                    info('Patched setup.py to disable host-detected -mavx2 for Android')
                    open('setup.py', 'w', encoding='utf-8').write(patched)

            setup_template = open(join("buildconfig", "Setup.Android.SDL2.in")).read()

            png = self.get_recipe('png', self.ctx)
            png_lib_dir = join(png.get_build_dir(arch.arch), '.libs')
            png_inc_dir = png.get_build_dir(arch)

            jpeg = self.get_recipe('jpeg', self.ctx)
            jpeg_inc_dir = jpeg_lib_dir = jpeg.get_build_dir(arch.arch)

            sdl_mixer_includes = ""
            sdl2_mixer_recipe = self.get_recipe('sdl2_mixer', self.ctx)
            for include_dir in sdl2_mixer_recipe.get_include_dirs(arch):
                sdl_mixer_includes += f"-I{include_dir} "

            sdl2_image_includes = ""
            sdl2_image_recipe = self.get_recipe('sdl2_image', self.ctx)
            for include_dir in sdl2_image_recipe.get_include_dirs(arch):
                sdl2_image_includes += f"-I{include_dir} "

            setup_file = setup_template.format(
                sdl_includes=(
                    " -I" + join(self.ctx.bootstrap.build_dir, 'jni', 'SDL', 'include') +
                    " -L" + join(self.ctx.bootstrap.build_dir, "libs", str(arch)) +
                    " -L" + png_lib_dir + " -L" + jpeg_lib_dir + " -L" + arch.ndk_lib_dir_versioned),
                sdl_ttf_includes="-I" + join(self.ctx.bootstrap.build_dir, 'jni', 'SDL2_ttf'),
                sdl_image_includes=sdl2_image_includes,
                sdl_mixer_includes=sdl_mixer_includes,
                jpeg_includes="-I" + jpeg_inc_dir,
                png_includes="-I" + png_inc_dir,
                freetype_includes=""
            )
            open("Setup", "w").write(setup_file)

    def install_python_package(self, arch, name=None, env=None, is_dir=True):
        """
        Install compiled pygame-ce directly from setup.py build output to avoid
        pip invoking pyproject.toml's meson-python backend for a native build.
        """
        if env is None:
            env = self.get_recipe_env(arch)

        info(f'Installing {self.name} into site-packages (via build_py + copy)')
        hostpython = sh.Command(self.hostpython_location)
        target_dir = self.ctx.get_python_install_dir(arch.arch)
        dest_pkg = join(target_dir, 'pygame')

        with current_directory(self.get_build_dir(arch.arch)):
            shprint(hostpython, 'setup.py', 'build_py', _env=env)
            build_libs = glob.glob(join('build', 'lib.*'))
            if not build_libs:
                raise RuntimeError('pygame-ce build/lib.* directory not found after build_ext/build_py')
            src_pkg = join(build_libs[0], 'pygame')
            if not exists(src_pkg):
                raise RuntimeError(f'pygame-ce package dir not found: {src_pkg}')

            so_files = glob.glob(join(src_pkg, '*.so'))
            info(f'Copying {len(so_files)} compiled .so modules from {src_pkg} to {dest_pkg}')
            if len(so_files) < 10:
                raise RuntimeError(f'Expected >=10 compiled pygame-ce .so files, got {len(so_files)}: {so_files}')

            os.makedirs(target_dir, exist_ok=True)
            if exists(dest_pkg):
                shutil.rmtree(dest_pkg)
            shutil.copytree(src_pkg, dest_pkg)

            for asset in (
                'freesansbold.ttf',
                'pygame.ico',
                'pygame_icon.icns',
                'pygame_icon.bmp',
                'pygame_icon_mac.bmp',
            ):
                src_asset = join('src_py', asset)
                if exists(src_asset):
                    shutil.copy2(src_asset, join(dest_pkg, asset))

            # Clean build_py/so bytecode mismatches if any; compileall is handled by p4a/buildozer
            if not exists(join(dest_pkg, 'freesansbold.ttf')):
                raise RuntimeError('freesansbold.ttf missing in installed pygame-ce package')

    def get_recipe_env(self, arch):
        env = super().get_recipe_env(arch)
        # Prevent setup.py from adding -Werror on GitHub Actions (CI=true)
        env.pop('CI', None)
        env['USE_SDL2'] = '1'
        env["PYGAME_CROSS_COMPILE"] = "TRUE"
        env["PYGAME_ANDROID"] = "TRUE"
        env['ANDROID_ROOT'] = join(self.ctx.ndk.sysroot, 'usr')
        if arch.arch == 'arm64-v8a':
            env['MAC_ARCH'] = 'arm64'
        return env


recipe = PygameCERecipe()
