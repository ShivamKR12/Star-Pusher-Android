import os
import copy
import random
from settings import OUTSIDE_DECORATION_PCT

def is_wall_tile(map_obj, x, y):
    if x < 0 or x >= len(map_obj) or y < 0 or y >= len(map_obj[x]):
        return False
    return map_obj[x][y] in ('#', 'x')

def flood_fill(map_obj, x, y, old_char, new_char):
    stack = [(x, y)]
    while stack:
        cx, cy = stack.pop()
        if map_obj[cx][cy] == old_char:
            map_obj[cx][cy] = new_char
            if cx < len(map_obj) - 1: stack.append((cx + 1, cy))
            if cx > 0: stack.append((cx - 1, cy))
            if cy < len(map_obj[cx]) - 1: stack.append((cx, cy + 1))
            if cy > 0: stack.append((cx, cy - 1))

def decorate_map(map_obj, start_xy, outside_deco_keys):
    start_x, start_y = start_xy
    map_copy = copy.deepcopy(map_obj)

    for x in range(len(map_copy)):
        for y in range(len(map_copy[0])):
            if map_copy[x][y] in ('$', '.', '@', '+', '*'):
                map_copy[x][y] = ' '

    flood_fill(map_copy, start_x, start_y, ' ', 'o')

    for x in range(len(map_copy)):
        for y in range(len(map_copy[0])):
            if map_copy[x][y] == '#':
                if (is_wall_tile(map_copy, x, y-1) and is_wall_tile(map_copy, x+1, y)) or \
                   (is_wall_tile(map_copy, x+1, y) and is_wall_tile(map_copy, x, y+1)) or \
                   (is_wall_tile(map_copy, x, y+1) and is_wall_tile(map_copy, x-1, y)) or \
                   (is_wall_tile(map_copy, x-1, y) and is_wall_tile(map_copy, x, y-1)):
                    map_copy[x][y] = 'x'
            elif map_copy[x][y] == ' ' and random.randint(0, 99) < OUTSIDE_DECORATION_PCT:
                map_copy[x][y] = random.choice(outside_deco_keys)
    return map_copy

def read_levels_file(filename):
    if not os.path.exists(filename):
        return [{
            'width': 5, 'height': 5, 'goals': [(3, 3)],
            'mapObj': [['#','#','#','#','#'],['#',' ',' ',' ','#'],['#',' ','@',' ','#'],['#',' ',' ',' ','#'],['#','#','#','#','#']],
            'startState': {'player': (2, 2), 'stepCounter': 0, 'stars': [(2, 3)]}
        }]
    
    with open(filename, 'r', encoding='utf-8') as map_file:
        content = map_file.readlines() + ['\r\n']

    levels = []
    map_text_lines = []
    
    for line in content:
        line = line.rstrip('\r\n')
        if ';' in line:
            line = line[:line.find(';')]

        if line != '':
            map_text_lines.append(line)
        elif line == '' and map_text_lines:
            max_width = max(len(l) for l in map_text_lines)
            for i in range(len(map_text_lines)):
                map_text_lines[i] += ' ' * (max_width - len(map_text_lines[i]))

            map_obj = [[map_text_lines[y][x] for y in range(len(map_text_lines))] for x in range(max_width)]
            
            start_x, start_y = None, None
            goals, stars = [], []
            
            for x in range(max_width):
                for y in range(len(map_obj[x])):
                    if map_obj[x][y] in ('@', '+'):
                        start_x, start_y = x, y
                    if map_obj[x][y] in ('.', '+', '*'):
                        goals.append((x, y))
                    if map_obj[x][y] in ('$', '*'):
                        stars.append((x, y))

            game_state_obj = {'player': (start_x, start_y), 'stepCounter': 0, 'stars': stars}
            levels.append({
                'width': max_width, 'height': len(map_obj),
                'mapObj': map_obj, 'goals': goals, 'startState': game_state_obj
            })
            map_text_lines = []
    return levels
