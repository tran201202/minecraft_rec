from ursina import *
from ursina.prefabs.first_person_controller import FirstPersonController
import random
import math
from functools import lru_cache

app = Ursina()
sky_bg = load_texture('Assets/Textures/sky.jpg')

block_model = "Assets/Models/Block.obj"
tree = 'Assets/Models/Lowpoly_tree_sample.obj'

grass = load_texture('Assets/Textures/grass.png')
dirt = load_texture('Assets/Textures/dirt.png')
stone = load_texture('Assets/Textures/stone.png')
brick = load_texture('Assets/Textures/Brick.png')
wood = load_texture('Assets/Textures/Wood.png')

hotbar_textures = [grass, dirt, stone, brick, wood]
hotbar_index = 4

build_sfx = Audio('Assets/SFX/Build_Sound.wav', loop = False, autoplay = False)

mapsize = 40
bedrock_y =-2
tree_spawn = 0.003
forest_multiplier=4
spawn_clear = 3

half = mapsize // 2
neighbors = ((1, 0, 0), (-1, 0, 0), (0,1,0),(0,-1,0),(0,0,1),(0,0,-1))

world = {}
dug = set()

def grid_keys(pos):
    return (int(round(pos[0]))),(int(round(pos[1]))),(int(round(pos[2])))

class sky(Entity):
    def __init__(self):
        super().__init__(
            parent=scene,
            model='cube',
            texture=sky_bg,
            scale=150,
            double_sided=True
        )

class Block(Button):
    def __init__(
        self,
        position=(0,0,0),
        texture="Assets/Textures/Wood.png",
        breakable=True,
        tint = color.white
    ):
        super().__init__(
            parent=scene,
            position=position,
            model="Assets/Models/Block.obj",
            origin_y=0.5,
            texture=texture,
            color=tint,
            highlight_color=color.light_gray,
            scale=0.5,
            collider="box",
            
        )
        self.breakable = breakable
        self.key = grid_keys(position)
        world[self.key] = self

    def input(self, key):
        if not self.hovered:
            return

        # Place a block on the face you are looking at
        if key == 'right mouse down':
            #build_sound.play()
            new_pos = grid_keys(self.position + mouse.normal)
            if new_pos in world:
                return
            hand.swing()
            Block(position=self.position + mouse.normal,
                  texture=hotbar_textures[hotbar_index])

        # Break this block
        elif key == 'left mouse down' and self.breakable:
            #build_sound.play()
            hand.swing()
            world.pop(self.key, None)
            dug.add(self.key)
            x, y, z = self.key
            destroy(self)
            for dx, dy, dz in neighbors:
                spawn_natural(x+dx,y+dy,z+dz)


    def swing(self):
        self.position = self.break_position
        self.animate_position(self.rest_position, duration=0.15)

class hand(Entity):
    """The block you are holding, shown in the bottom-right of the screen."""
    def __init__(self):
        super().__init__(
            parent=camera.ui,
            model=block_model,
            texture=hotbar_textures[hotbar_index],
            scale=0.08,
            rotation=Vec3(150, -10, 0),
            position=Vec2(0.6, -0.45)
        )
        self.rest_position = Vec2(0.6, -0.45)
        self.swing_position = Vec2(0.5, -0.35)

    def swing(self):
        self.position = self.swing_position
        self.animate_position(self.rest_position, duration=0.15)

class hotbar(Entity):
    def __init__(self):
        super().__init__(parent=camera.ui)
        self.slots = []
        for i, tex in enumerate(hotbar_textures):
            slot = Entity(
                parent=self,
                model='quad',
                texture=tex,
                scale=0.07,
                position=Vec2((i-2)*0.09, -0.43)
            )
            Text(parent=camera.ui, text=str(i+1), scale=0.8,
                 position=Vec2((i-2)*0.09-0.03, -0.39))
            self.slots.append(slot)
        self.refresh()

    def refresh(self):
        for i, slot in enumerate(self.slots):
            if i == hotbar_index:
                slot.scale = 0.09
                slot.color = color.white
            else:
                slot.scale = 0.07
                slot.color = color.gray
        hand.texture = hotbar_textures[hotbar_index]

    def input(self, key):
        global hotbar_index

        # Pick a block with keys 1-5
        if key in ('1', '2', '3', '4', '5'):
            hotbar_index = int(key) - 1
            self.refresh()

        # Or with the mouse wheel
        elif key == 'scroll up':
            hotbar_index = (hotbar_index - 1) % len(hotbar_textures)
            self.refresh()
        elif key == 'scroll down':
            hotbar_index = (hotbar_index + 1) % len(hotbar_textures)
            self.refresh()


# ---------- Terrain ----------
@lru_cache(maxsize=None)
def ground_height(x, z):
    """Smooth rolling hills made from sine waves (0 to 3 blocks high)."""
    h = math.sin(x * 0.35) + math.cos(z * 0.3) + math.sin((x + z) * 0.2)
    return int(round((h + 3) / 2))


def in_map(x, z):
    return -half <= x < half and -half <= z < half


def is_natural_solid(x, y, z):
    """Is this spot part of the ground (and not dug out yet)?"""
    return (in_map(x, z)
            and bedrock_y <= y <= ground_height(x, z)
            and (x, y, z) not in dug)


def is_open(x, y, z):
    """Can you see through this spot? (air, a dug hole, or outside the map)"""
    if y < bedrock_y:
        return False            # nobody looks at the world from under bedrock
    return not is_natural_solid(x, y, z)


def make_natural_block(x, y, z):
    top = ground_height(x, z)
    if y == bedrock_y:
        Block((x, y, z), stone, breakable=False, tint=color.dark_gray)
    elif y == top:
        Block((x, y, z), grass)
    elif y >= top - 1:
        Block((x, y, z), dirt)
    else:
        Block((x, y, z), stone)


def spawn_natural(x, y, z):
    """Create a hidden ground block once digging makes it visible."""
    if (x, y, z) in world or not is_natural_solid(x, y, z):
        return
    make_natural_block(x, y, z)


def tree_chance(x, z):
    """Trees grow in forests: some areas get many trees, others only a few."""
    if abs(x) <= spawn_clear and abs(z) <= spawn_clear:
        return 0
    forest = math.sin(x * 0.18 + 2) + math.cos(z * 0.21 - 1)    # -2 .. 2
    return tree_spawn * (forest_multiplier if forest > 0.8 else 1)


def generate_world():
    highest = 0
    trees = 0
    for x in range(-half, half):
        for z in range(-half, half):
            top = ground_height(x, z)
            highest = max(highest, top)

            # Only create blocks you can actually see. Blocks buried
            # inside the ground get created later, when you dig next to them.
            for y in range(bedrock_y, top + 1):
                if any(is_open(x + dx, y + dy, z + dz) for dx, dy, dz in neighbors):
                    make_natural_block(x, y, z)

            if random.random() < tree_chance(x, z):
                Entity(
                    model=tree,
                    position=(x, top + 0.6, z),
                    scale=random.uniform(0.12, 0.2),
                    rotation_y=random.randint(0, 359),
                    collider='box'
                )
                trees += 1

    print(f'World ready: {len(world)} blocks, {trees} trees')
    return highest


highest_ground = generate_world()
spawn_point = Vec3(0, highest_ground + 3, 0)

player = FirstPersonController(position=spawn_point)
camera.fov = 90
Sky()
hand = hand()
hotbar = hotbar()


# ---------- Global controls ----------
def input(key):
    # Reset player position
    if key == 'r':
        player.position = spawn_point

    elif key == 'escape':
        application.quit()


def update():
    # Fell off the map? Respawn.
    if player.y < -20:
        player.position = spawn_point

app.run()