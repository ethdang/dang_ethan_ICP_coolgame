import pygame as pg
from settings import *
from playerResource import * # access player resource
from pygame.sprite import Sprite # import sprite
from utils import *

from os import path # import path from our operating system
from random import * # get random

vec = pg.math.Vector2

def collide_hit_rect(one, two):
    return one.hit_rect.colliderect(two.rect)

def collide_with_walls(sprite, group, dir):
    if dir == 'x': # checking for x collision
        # me, wall, destroy, return if we actually collided
        hits = pg.sprite.spritecollide(sprite, group, False, collide_hit_rect)

        if hits:
            # if we are colliding from the right
            if hits[0].rect.centerx > sprite.hit_rect.centerx:
                # reposition sprite to the left side of the wall
                sprite.pos.x = hits[0].rect.left - sprite.hit_rect.width / 2
            if hits[0].rect.centerx < sprite.hit_rect.centerx:
                sprite.pos.x = hits[0].rect.right + sprite.hit_rect.width / 2

            sprite.vel.x = 0
            sprite.hit_rect.centerx = sprite.pos.x

    if dir == 'y-floor':
        sprite.hit_rect.centery += 2
        hits = pg.sprite.spritecollide(sprite, group, False, collide_hit_rect) 

        if hits:
            if hits[0].rect.centery > sprite.hit_rect.centery:
                sprite.pos.y = hits[0].rect.top - sprite.hit_rect.height / 2
                # sprite.vel.y = 0
                sprite.touching_ground = True

            sprite.vel.y = 0
            sprite.hit_rect.centery = sprite.pos.y
        
        elif sprite.touching_ground:
            sprite.touching_ground = False

        sprite.hit_rect.centery -= 2

    if dir == 'y-ciel':
        hits = pg.sprite.spritecollide(sprite, group, False, collide_hit_rect) 

        if hits:
            if hits[0].rect.centery < sprite.hit_rect.centery: # ceiling
                sprite.pos.y = hits[0].rect.bottom + sprite.hit_rect.height / 2

            sprite.vel.y = 0
            sprite.hit_rect.centery = sprite.pos.y
    if dir == 'y':
        hits = pg.sprite.spritecollide(sprite, group, False, collide_hit_rect)
        
        if hits:
            # if we are colliding from the right
            if hits[0].rect.centery > sprite.hit_rect.centery:
                # reposition sprite to the left side of the wall
                sprite.pos.y = hits[0].rect.top - sprite.hit_rect.height / 2
            if hits[0].rect.centery < sprite.hit_rect.centery:
                sprite.pos.y = hits[0].rect.bottom + sprite.hit_rect.height / 2

            sprite.vel.y = 0
            sprite.hit_rect.centery = sprite.pos.y

class Player(Sprite):
    def __init__(self, game, grid_pos, remote=False):
        # put it in the all sprites group immediately
        self.groups = game.all_sprites

        Sprite.__init__(self, self.groups) # initialize sprite

        self.game = game # allow the player to access game
        self.remote = remote

        self.spritesheet = Spritesheet(path.join(self.game.image_dir, "sprite_sheet.png"))
        self.image = self.spritesheet.get_image(0,0,TILESIZE, TILESIZE)
        self.image.set_colorkey(BLACK) # set black pixels invisible
        # self.image = pg.Surface((TILESIZE, TILESIZE))
        # self.image.fill(WHITE)

        self.rect = self.image.get_rect()
        self.hit_rect = PLAYER_HIT_RECT

        self.vel = vec(0,0)
        self.pos = grid_pos * TILESIZE
        self.target_pos = vec(self.pos)
        self.acc = vec(0,0) # velocity

        self.facing_dir = 1 # 1 is right, 0 center, -1 left
        self.previous_dir = 1

        # animation stuff
        self.last_update = 0
        self.current_frame = 0
        self.load_images()

        self.final_time = 0 # final time of completion

        self.freeze_movement = False
        self.has_won = False
        self.has_died = False

        self.state = 0

        self.touching_ground = False

    def set_remote_position(self, x, y):
        self.target_pos = vec(x, y)

    def get_keys(self):
        self.vel = vec(0, 0)

        if (self.freeze_movement):
            return # dont get keys

        # reset v so it doesnt fly away
        # listen for events specific to keys
        # change velocity based on which key is pressed
        self.state = "idle"

        keys = pg.key.get_pressed() # get pressed keys

        self.previous_dir = self.facing_dir

        if keys[pg.K_LEFT] or keys[pg.K_a]: # left
            # self.vel.x = -PLAYER_SPEED
            self.acc.x = -PLAYER_SPEED

            self.state = "walking"
            self.facing_dir = -1
        if keys[pg.K_RIGHT] or keys[pg.K_d]: # right
            # self.vel.x = PLAYER_SPEED
            self.acc.x = PLAYER_SPEED
            
            self.state = "walking"
            self.facing_dir = 1

        # jump
        if (keys[pg.K_UP] or keys[pg.K_w] or keys[pg.K_SPACE]) and self.touching_ground: # if up is pressed and touching ground
            self.acc.y = -PLAYER_JUMP
            self.touching_ground = False
            self.state = "jumping"
        # else:
        #     self.acc.y += GRAVITY * self.game.dt

        # if keys[pg.K_DOWN] or keys[pg.K_s]: # down
        #     self.vel.y = PLAYER_SPEED 
        # if keys[pg.K_UP] or keys[pg.K_w]:# and self.touching_ground # up
        #     self.vel.y = -PLAYER_SPEED

        # justpressedkeys = pg.key.get_just_pressed()

        # if (justpressedkeys[pg.K_UP] or justpressedkeys[pg.K_w]) and self.touching_ground:
        #     self.vel.y -= PLAYER_JUMP
        #     self.touching_ground = False
        #     self.state = "jumping"
        # elif not self.touching_ground:
        #     self.vel.y += GRAVITY * self.game.dt
        #     self.state = "falling"

    def handle_collision(self):
        # mob_hits = pg.sprite.spritecollide(self, self.game.all_mobs, False)
        collectable_hits = pg.sprite.spritecollide(self, self.game.all_collectables, False)
        win_hits = pg.sprite.spritecollide(self, self.game.all_win_tile, False)
        kill_hits = pg.sprite.spritecollide(self, self.game.all_kill_tile, False)

        # if mob_hits:
        #     mob_hits[0].kill()
        #     # print("killed em")
        
        if collectable_hits:
            hit = collectable_hits[0]
            COLLECTED[hit.collectableID] += hit.value # add value to dict by id

            for i in range(10):
                pos = vec(hit.pos.x, hit.pos.y)
                Particle(self.game, pos, 50)
            
            hit.kill() # get rid of coin
            self.game.score += 1
            self.game.coin_collect.play()

        if win_hits and not self.has_won:
            print("player win")
            self.acc = vec(0,0)
            self.rect.center = self.pos
            # send win to server or finish the local turn
            self.final_time = self.game.current_time # set final time
            if self.game.pass_and_play:
                self.game.finish_local_turn()
            elif self.game.network:
                self.game.network.send(
                    f"finished:{self.game.client_number}:{self.final_time}"
                )
            
            self.has_won = True
            self.freeze_movement = True
            # player dances, add anim later

        if kill_hits and not self.has_died and not self.has_won:
            self.die()

    def die(self): # die function
        if self.has_died: # already died, skip
            return

        self.has_died = True # set die
        self.freeze_movement = True # freeze
        self.vel = vec(0, 0) # reset
        self.acc = vec(0, 0)

        if self.game.pass_and_play: # call finish local death
            self.game.finish_local_death()
        elif self.game.network: # send to server
            self.game.network.send(f"died:{self.game.client_number}")

    def respawn(self):
        self.has_died = False
        self.vel = vec(0,0)
        self.acc = vec(0,0)
        self.rect.center = self.pos
        self.pos = self.game.player_spawn * TILESIZE


    def animate(self):
        # use the time element to get now
        if (self.state == "idle"):
            self.animateFrames(self.idle_frames)
        elif (self.state == "walking" and self.touching_ground):
            self.animateFrames(self.walk_frames)
        elif (self.state == "falling"):
            self.animateFrames(self.fall_frames)
        elif (self.state == "jumping"):
            self.animateFrames(self.jump_frames)

    def animateFrames(self, frames):
        now = pg.time.get_ticks()

        if now - self.last_update > 125:
            self.last_update = now
            self.current_frame = (self.current_frame + 1) % len(frames) # loop the frames
            bottom = self.rect.bottom
            self.image = frames[self.current_frame]
            self.rect = self.image.get_rect()
            self.rect.bottom = bottom
            if self.facing_dir == -1: # if our direction is not the default (1 facing right)
                self.image = pg.transform.flip(self.image, True, False) # flip it


    def load_images(self):
        self.idle_frames = [self.spritesheet.get_image(0,0,TILESIZE, TILESIZE),
                            self.spritesheet.get_image(TILESIZE,0,TILESIZE, TILESIZE)
                            ]
        
        self.walk_frames = [self.spritesheet.get_image(TILESIZE * 4, 0 ,TILESIZE, TILESIZE),
                            self.spritesheet.get_image(TILESIZE * 5, 0 ,TILESIZE, TILESIZE),
                            self.spritesheet.get_image(TILESIZE * 6, 0 ,TILESIZE, TILESIZE),
                            self.spritesheet.get_image(TILESIZE * 5, 0 ,TILESIZE, TILESIZE)
                            ]

        self.jump_frames = [self.spritesheet.get_image(TILESIZE * 2, 0, TILESIZE, TILESIZE)]
        self.fall_frames = [self.spritesheet.get_image(TILESIZE * 3, 0, TILESIZE, TILESIZE)]

    def update(self):
        if self.remote: # if this a remote player
            interpolation = min(1, 12 * self.game.dt) # smoothen
            self.pos += (self.target_pos - self.pos) * interpolation
            self.rect.center = self.pos
            return # ignore the movement

        if self.has_died:
            return
        
        if self.game.game_state == "menu":
            return # dont do anything in menu
        elif self.game.game_state == "started" and not self.has_won:
            self.freeze_movement = False # game started, unfreeze movement
            # would be better to instantiate player on game start instead...

        # if self.freeze_movement:
        #     return

        # if (self.state == "jumping" or self.state == "falling"):
        self.acc = vec(0,0)
        if (not self.touching_ground):
            self.acc.y = self.vel.y + GRAVITY * self.game.dt # reset every frame

        self.get_keys()

        if (not self.freeze_movement):
            self.acc.x += self.vel.x * PLAYER_FRIC
            self.acc.y += self.vel.y 

        self.vel += self.acc

        self.animate()
        
        self.rect.center = self.pos
        self.pos += self.vel + 0.5 * self.acc

        self.hit_rect.centerx = self.pos.x
        collide_with_walls(self, self.game.all_walls, 'x')
        self.hit_rect.centery = self.pos.y
        collide_with_walls(self, self.game.all_walls, 'y-floor')
        collide_with_walls(self, self.game.all_walls, 'y-ciel')
        self.rect.center = self.hit_rect.center
        
        self.handle_collision()
        
class Wall(Sprite):
    def __init__(self, game, grid_pos, sprite_name):
        # put it in the all sprites group immediately
        self.groups = game.all_sprites, game.all_walls

        Sprite.__init__(self, self.groups) # initialize sprite

        self.game = game # allow the wall to access game

        self.image = pg.Surface((TILESIZE, TILESIZE))
        self.spritesheet = Spritesheet(path.join(self.game.image_dir, sprite_name))
        self.image = self.spritesheet.get_image(0,0,TILESIZE, TILESIZE)
        self.image.set_alpha(randrange(230, 255))

        self.rect = self.image.get_rect()

        self.pos = grid_pos * TILESIZE

        self.rect.x = self.pos.x
        self.rect.y = self.pos.y

        self.camera_offset = 0 # cannot set camera offset because we cannot access player at init

    def update(self):
        pass
        # self.camera_offset = self.game.player.pos - vec(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)
        
        # # clamp to fit within world bounds
        # self.camera_offset.x = pg.math.clamp(self.camera_offset.x, 0, WORLD_WIDTH - SCREEN_WIDTH) 
        # self.camera_offset.y = pg.math.clamp(self.camera_offset.y, 0, WORLD_HEIGHT - SCREEN_HEIGHT)
        # self.screen_pos = self.pos - self.camera_offset

        # self.rect.x = self.screen_pos.x
        # self.rect.y = self.screen_pos.y

class NoTouchWall(Sprite):
    def __init__(self, game, grid_pos, sprite_name):
        # put it in the all sprites group immediately
        self.groups = game.all_sprites, game.all_no_touch

        Sprite.__init__(self, self.groups) # initialize sprite

        self.game = game # allow the wall to access game

        self.image = pg.Surface((TILESIZE, TILESIZE))
        self.spritesheet = Spritesheet(path.join(self.game.image_dir, sprite_name))
        self.image = self.spritesheet.get_image(0,0,TILESIZE, TILESIZE)
        self.image.set_alpha(randrange(200, 220)) # create slight dynamic variation
        self.rect = self.image.get_rect()

        self.pos = grid_pos * TILESIZE

        self.rect.x = self.pos.x
        self.rect.y = self.pos.y

class WinTile(Sprite):
    def __init__(self, game, grid_pos, sprite_name):
        # put it in the all sprites group immediately
        self.groups = game.all_sprites, game.all_win_tile

        Sprite.__init__(self, self.groups) # initialize sprite

        self.game = game # allow the wall to access game

        self.image = pg.Surface((TILESIZE, TILESIZE))
        self.spritesheet = Spritesheet(path.join(self.game.image_dir, sprite_name))
        self.image = self.spritesheet.get_image(0,0,TILESIZE, TILESIZE)
        self.image.set_alpha(randrange(200, 220)) # create slight dynamic variation
        self.rect = self.image.get_rect()

        self.pos = grid_pos * TILESIZE

        self.rect.x = self.pos.x
        self.rect.y = self.pos.y

class KillTile(Sprite):
    def __init__(self, game, grid_pos):
        self.groups = game.all_sprites, game.all_kill_tile
        
        Sprite.__init__(self, self.groups) # initialize sprite

        self.game = game # allow the wall to access game

        # ideally going to be just outside camera so we dont really need sprite
        self.image = pg.Surface((TILESIZE, TILESIZE))
        self.spritesheet = Spritesheet(path.join(self.game.image_dir, "dirt.png"))
        self.image = self.spritesheet.get_image(0,0,TILESIZE, TILESIZE)
        self.image.set_alpha(randrange(200, 220)) # create slight dynamic variation
        self.rect = self.image.get_rect()

        self.pos = grid_pos * TILESIZE

        self.rect.x = self.pos.x
        self.rect.y = self.pos.y

class MouseTile(Sprite):
    def __init__(self, game):
        self.groups = game.all_sprites, game.all_mouse_tile
        # might not want to group it in all sprites...
        
        Sprite.__init__(self, self.groups) # initialize sprite

        self.game = game

        self.image = pg.Surface((TILESIZE, TILESIZE))
        self.spritesheet = Spritesheet(path.join(self.game.image_dir, "dirt.png"))
        self.image = self.spritesheet.get_image(0,0,TILESIZE, TILESIZE)
        self.image.set_alpha(randrange(200, 220))
        self.rect = self.image.get_rect()

        self.pos = vec(0, 0)

        self.rect.x = self.pos.x
        self.rect.y = self.pos.y

    def update(self):
        if self.game.game_state != "placement":
            self.game.pending_placement_clicks.clear()
            return # only allow placement in placement phase
        if self.game.pass_and_play:
            if not self.game.local_placement_active:
                self.game.pending_placement_clicks.clear()
                return # wait until the local player starts placing
        elif self.game.player_status.get(self.game.client_number) == "placed":
            self.game.pending_placement_clicks.clear()
            return # already placed
        
        # get mouse pos, but center it
        self.pos = vec(pg.mouse.get_pos()[0] - TILESIZE/2, pg.mouse.get_pos()[1] - TILESIZE/2)
        # round it to intervales of our tilesize
        rounded_pos = vec(round(self.pos.x / TILESIZE), round(self.pos.y / TILESIZE)) * TILESIZE
        # move to pos
        self.rect.x = rounded_pos.x 
        self.rect.y = rounded_pos.y

        # handle each click event once instead of checking the held mouse button
        if self.game.pending_placement_clicks:
            click_position = self.game.pending_placement_clicks.pop(0)
            print("click")
            tile_x = round((click_position[0] - TILESIZE / 2) / TILESIZE)
            tile_y = round((click_position[1] - TILESIZE / 2) / TILESIZE)
            pos = vec(tile_x, tile_y) # wall wants tile coords

            for i in range(30): # particle before to make it under wall
                Particle(self.game, pos, 20)

            if self.game.pass_and_play:
                self.game.place_local_crate(pos)
            elif self.game.network:
                # send network pos of new wall
                self.game.network.send(f"placed:{self.game.client_number}:{"crate.png"}:{pos.x}:{pos.y}")
                self.game.player_status[self.game.client_number] = "placed" # set to placed
                Wall(self.game, pos, "crate.png")

class Particle(Sprite):
    def __init__(self, game, grid_pos, radius):
        # put it in the all sprites group immediately
        self.groups = game.all_sprites, game.all_particles

        Sprite.__init__(self, self.groups) # initialize sprite

        self.game = game # allow the wall to access game

        self.image = pg.Surface((TILESIZE / 8, TILESIZE / 8)) # make it small
        self.image.fill(WHITE)

        self.rect = self.image.get_rect()
        # need to make it spawn at player and not visually at top left corner
        
        self.speed = randint(4, 10) # random speed

        # THANK YOU PEISHO WANG FOR CIRCLE FORMULA
        self.vel = vec(0,0) # initialize velocity
        
        self.vel.x = randrange(-radius, radius + 1) # choose random number in radius
        self.vel.y = sqrt(radius**2 - self.vel.x**2) * choice((-1, 1)) # use pythagoren theorum to make circular
        
        self.pos = grid_pos * TILESIZE

        # timer will start the moment it is instantiated
        self.countdown = Cooldown(400) # in milliseconds
        self.countdown.event_time = floor(pg.time.get_ticks()/1000)

        self.triggeredParticle = 0

    def update(self):
        if not self.triggeredParticle:
            self.countdown.start()
            self.triggeredParticle = True

        self.countdown.ticking()

        self.pos += self.vel * self.speed * self.game.dt
        self.rect.x = self.pos.x + TILESIZE/2
        self.rect.y = self.pos.y + TILESIZE/2

        # if it reached the end of it's lifetime, kill
        if self.countdown.ready():
            self.kill()
        
class Mob(Sprite):
    def __init__(self, game, grid_pos):
        # put it in the all sprites group immediately
        self.groups = game.all_sprites, game.all_mobs

        Sprite.__init__(self, self.groups) # initialize sprite

        self.game = game # allow the mob to access game

        self.image = pg.Surface((TILESIZE, TILESIZE))

        self.rect = self.image.get_rect()

        self.speed = MOB_SPEED

        self.spritesheet = Spritesheet(path.join(self.game.image_dir, "enemy.png"))
        self.image = self.spritesheet.get_image(0,0,TILESIZE, TILESIZE)
        self.image.set_colorkey(BLACK) # set black pixels invisible
        
        self.last_update = 0
        self.current_frame = 0
        self.load_images()

        self.pos = grid_pos * TILESIZE
        self.vel = vec(0,0)

        self.rect.x = self.x
        self.rect.y = self.y

        self.hit_rect = MOB_HIT_RECT

        self.player = 0

    def load_images(self):
            self.idle_frames = [self.spritesheet.get_image(0,0,TILESIZE, TILESIZE),
                                self.spritesheet.get_image(TILESIZE,0,TILESIZE, TILESIZE)
                                ]
            
            self.walk_frames = [self.spritesheet.get_image(TILESIZE * 4, 0 ,TILESIZE, TILESIZE),
                                self.spritesheet.get_image(TILESIZE * 5, 0 ,TILESIZE, TILESIZE),
                                self.spritesheet.get_image(TILESIZE * 6, 0 ,TILESIZE, TILESIZE),
                                self.spritesheet.get_image(TILESIZE * 5, 0 ,TILESIZE, TILESIZE)
                                ]
    
            self.jump_frames = [self.spritesheet.get_image(TILESIZE * 2, 0, TILESIZE, TILESIZE)]
            self.fall_frames = [self.spritesheet.get_image(TILESIZE * 3, 0, TILESIZE, TILESIZE)]
                
    # uses autocomplete by creating a chase method using pos vectors and chase obj
    def chase(self, obj):
        if self.pos.x < obj.pos.x:
            self.vel.x = self.speed
            self.dir = "right"
        elif self.pos.x > obj.pos.x:
            self.vel.x = -self.speed
            self.dir = "left"
        else:
            self.vel.x = 0

        if self.pos.y < obj.pos.y:
            self.vel.y = self.speed
        elif self.pos.y > obj.pos.y:
            self.vel.y = -self.speed
        else:
            self.vel.y = 0

    def update(self):
        if self.player == 0:
            self.player =  self.game.player

        self.chase(self.game.player)
        self.rect.center = self.pos
        self.pos += self.vel * self.game.dt
        self.hit_rect.centerx = self.pos.x
        collide_with_walls(self, self.game.all_walls, 'x')
        self.hit_rect.centery = self.pos.y
        collide_with_walls(self, self.game.all_walls, 'y')

class Collectable(Sprite): # later on... sprite instead of color
    def __init__(self, game, grid_pos, color, collectableID, value):
        self.groups = game.all_sprites, game.all_collectables
        Sprite.__init__(self, self.groups) # initialize sprite
        self.game = game # allow the wall to access game

        self.collectableID = collectableID # use an id for multiple collectable types
        self.value = value

        self.image = pg.Surface((TILESIZE, TILESIZE))
        self.image.fill(color)
        self.rect = self.image.get_rect()

        self.pos = grid_pos * TILESIZE
        self.rect.x = self.x
        self.rect.y = self.y


class Camera(Sprite):
    def __init__(self, game, grid_pos, color):
            # put it in the all sprites group immediately
            self.groups = game.all_sprites
    
            Sprite.__init__(self, self.groups) # initialize sprite
    
            self.game = game # allow the mob to access game
    
            self.image = pg.Surface((TILESIZE, TILESIZE))
            self.image.fill(color)
    
            self.rect = self.image.get_rect()

            self.pos = grid_pos * TILESIZE
    
            self.rect.x = self.x
            self.rect.y = self.y

            self.player = 0

    def update(self):
        if self.player == 0:
            self.player = self.game.player

        self.pos = self.player.pos
        self.rect = self.player.rect