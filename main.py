# this file was created by Ethan Dang
# code inspired by Chris Bradfield who was inspired by Notch
# multiplayer code from TechWithTim https://www.techwithtim.net/tutorials/python-online-game-tutorial
# pygame ui https://pygame-gui.readthedocs.io/en/latest/quick_start.html

# import pygame because we are making a game; use pg so it's easier to access
import pygame as pg
import pygame_gui # pygame ui
import os as os
# import sprites so we can access our sprites
from sprites import *
# import settings so we can access our settings and use MODULARITY
from settings import *
from playerResource import *
from utils import *
from network import Network


'''
    TO START PLAYING: 
    1. run: python server.py
    2. in a seperate terminal, run: python main.py
'''


'''
    Data Types: 
        boolean, JSON, string, 
        integer, float, doubles

    Input (events): 
        keyboard, mouse, touch screen, 
        camera, motion, location, time?, power button,
        computer settings, micropphone, etc

    Process:
        cursor position, position of player, score,
        enemy position, velocity, aim in FPS, etc

    Output:
        graphics - things are drawn, sound - jump,
        haptics - vibration, etc

    Ultimate CHicken Horse Ripoff

        GOALS:
            be the last one standing
            be the best
        
        RULES:
            no player to player collision
            set pool of objects you can place

        FEEDBACK:
            lava
            particles
            score

        FREEDOM:
            you can build the map however you want
            beat the platform however you want
            choose your own strategy

'''


class Game: 
    def __init__(self):
        pg.init() # game engine
        pg.mixer.init() # sound

        # initialize the screen
        self.screen = pg.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        
        # set window title
        pg.display.set_caption(TITLE)

        self.running = True # game is running
        self.playing = True # game is playing

        self.clock = pg.time.Clock() # add clock
        self.start_time = 0
        self.current_time = 0
        self.override_end_sent = False

        self.high_score = 0 # store high score
        self.score = 0 # score current score

        self.player_spawn = 0 # store spawn point
        self.network_send_timer = 0

        self.loaded_players = {}

        self.player_status = {}

        self.player_finish_times = {}

        self.game_state = ""

        self.maps = []
        self.map_previews = []
        self.map_vote_buttons = []
        self.has_voted = False
        self.votes_received = 0
        self.voter_count = 0

        try: # try to connect to network
            self.network = Network()
            self.client_number = self.network.id
        except OSError as error: # if we cannot connect
            print("Could not connect to server:", error)
            self.network = None
            self.client_number = None

        self.setup_ui()


    def setup_ui(self):
        # set ui manager
        self.manager = pygame_gui.UIManager((SCREEN_WIDTH, SCREEN_HEIGHT), theme_path="quick_start.json")

        self.ready_button = pygame_gui.elements.UIButton(
            relative_rect=pg.Rect((SCREEN_WIDTH/2, SCREEN_HEIGHT/2),
            (100, 50)),
            text='ready up',
            manager=self.manager
            )
        self.ready_button.hide()
        
        # INFO PANEL
        self.info_panel = pygame_gui.elements.UIPanel(
            relative_rect=pg.Rect(20, SCREEN_HEIGHT - 120, 260, 100),
            starting_height=1,
            manager=self.manager
        )

        self.score_label = pygame_gui.elements.UILabel(
            relative_rect=pg.Rect(10, 8, 240, 34),
            text="Score: 0",
            manager=self.manager,
            container=self.info_panel,
            object_id="#score_label"
        )

        self.status_label = pygame_gui.elements.UILabel(
            relative_rect=pg.Rect(10, 52, 240, 34),
            text="Waiting...",
            manager=self.manager,
            container=self.info_panel,
            object_id="#status_label"
        )

        # CLIENT AND TIMER PANEL
        self.player_info_panel = pygame_gui.elements.UIPanel(
            relative_rect=pg.Rect(SCREEN_WIDTH - 280, 20, 260, 100),
            starting_height=1,
            manager=self.manager
        )

        self.client_id_label = pygame_gui.elements.UILabel(
            relative_rect=pg.Rect(10, 8, 240, 34),
            text="Client ID: --",
            manager=self.manager,
            container=self.player_info_panel,
            object_id="#client_id_label"
        )

        self.timer_label = pygame_gui.elements.UILabel(
            relative_rect=pg.Rect(10, 52, 240, 34),
            text="Time: 0.00s",
            manager=self.manager,
            container=self.player_info_panel,
            object_id="#timer_label"
        )
        self.player_info_panel.hide()

        # CENTER PANEL
        self.center_panel = pygame_gui.elements.UIPanel(
            relative_rect=pg.Rect(SCREEN_WIDTH//2 - UI_CENTER_WIDTH//2, SCREEN_HEIGHT//2 - UI_CENTER_HEIGHT//2, UI_CENTER_WIDTH, UI_CENTER_HEIGHT),
            starting_height=1,
            manager=self.manager
        )

        # MAP VOTING UI
        map_vote_width = 220
        map_vote_height = 220
        map_vote_gap = 20
        map_vote_start_x = (SCREEN_WIDTH - (3 * map_vote_width + 2 * map_vote_gap)) // 2
        map_vote_y = (SCREEN_HEIGHT - map_vote_height) // 2

        self.map_vote_1 = pygame_gui.elements.UIButton(
            relative_rect=pg.Rect(map_vote_start_x, map_vote_y, map_vote_width, map_vote_height),
            text='',
            manager=self.manager
        )
        self.map_vote_2 = pygame_gui.elements.UIButton(
            relative_rect=pg.Rect(map_vote_start_x + map_vote_width + map_vote_gap, map_vote_y, map_vote_width, map_vote_height),
            text='',
            manager=self.manager
        )
        self.map_vote_3 = pygame_gui.elements.UIButton(
            relative_rect=pg.Rect(map_vote_start_x + 2 * (map_vote_width + map_vote_gap), map_vote_y, map_vote_width, map_vote_height),
            text='',
            manager=self.manager
        )
        self.map_vote_title = pygame_gui.elements.UILabel(
            relative_rect=pg.Rect(80, 155, SCREEN_WIDTH - 160, 52),
            text="Choose a map",
            manager=self.manager,
            object_id="#map_vote_title"
        )
        self.map_vote_subtitle = pygame_gui.elements.UILabel(
            relative_rect=pg.Rect(80, 207, SCREEN_WIDTH - 160, 34),
            text="Vote for the course you want to play",
            manager=self.manager,
            object_id="#map_vote_subtitle"
        )
        self.map_vote_title.hide()
        self.map_vote_subtitle.hide()
        self.map_vote_buttons = (
            self.map_vote_1,
            self.map_vote_2,
            self.map_vote_3
        )
        for button in self.map_vote_buttons:
            button.hide()

        # use floor division to divide better

        self.center_panel_end = (
            SCREEN_WIDTH // 2 - UI_CENTER_WIDTH // 2,
            SCREEN_HEIGHT // 2 - UI_CENTER_HEIGHT // 2
        )


        # use "[0]" to get the x value since it will be the same
        self.center_panel_start = (self.center_panel_end[0], -UI_CENTER_HEIGHT)
        self.center_panel_move_time = 0.0
        self.center_panel_move_duration = 0.6

        self.center_panel_hiding = False

        self.center_panel.set_position(self.center_panel_start)
        self.center_panel.hide()

        self.center_panel_next_button = pygame_gui.elements.UIButton(
            relative_rect=pg.Rect(UI_CENTER_WIDTH/2 - 50, UI_CENTER_HEIGHT - 50, 100, 50),
            text="next",
            starting_height=2,
            manager=self.manager,
            container=self.center_panel
        )

        self.leaderboard_title = pygame_gui.elements.UILabel(
            relative_rect=pg.Rect(20, 10, UI_CENTER_WIDTH - 40, 45),
            text="Leaderboard",
            manager=self.manager,
            container=self.center_panel,
            object_id="#leaderboard_title"
        )

        self.leaderboard_labels = []

        self.center_panel.hide()

        # START MENU
        menu_width = 700
        menu_height = 600
        menu_x = (SCREEN_WIDTH - menu_width) // 2
        menu_y = (SCREEN_HEIGHT - menu_height) // 2
        self.menu_panel = pygame_gui.elements.UIPanel(
            relative_rect=pg.Rect(menu_x, menu_y, menu_width, menu_height),
            starting_height=2,
            manager=self.manager
        )

        self.menu_title_label = pygame_gui.elements.UILabel(
            relative_rect=pg.Rect(40, 22, menu_width - 80, 62),
            text="Average Chicken Horse",
            manager=self.manager,
            container=self.menu_panel,
            object_id="#menu_title"
        )

        self.menu_subtitle_label = pygame_gui.elements.UILabel(
            relative_rect=pg.Rect(50, 82, menu_width - 100, 30),
            text="Multiplayer lobby",
            manager=self.manager,
            container=self.menu_panel,
            object_id="#menu_subtitle"
        )

        self.lobby_players_title = pygame_gui.elements.UILabel(
            relative_rect=pg.Rect(60, 126, menu_width - 120, 35),
            text="Players in lobby",
            manager=self.manager,
            container=self.menu_panel,
            object_id="#lobby_heading"
        )

        self.lobby_player_labels = []
        for player_index in range(8): # max of 8
            self.lobby_player_labels.append(
                pygame_gui.elements.UILabel(
                    relative_rect=pg.Rect(80, 168 + player_index * 38, menu_width - 160, 34),
                    text=f"Player {player_index + 1}: waiting...",
                    manager=self.manager,
                    container=self.menu_panel,
                    object_id="#lobby_player"
                )
            )

        self.lobby_hint_label = pygame_gui.elements.UILabel(
            relative_rect=pg.Rect(50, 476, menu_width - 100, 30),
            text="Ready up when you're ready to play.",
            manager=self.manager,
            container=self.menu_panel,
            object_id="#menu_hint"
        )

        self.menu_start_button = pygame_gui.elements.UIButton(
            relative_rect=pg.Rect((menu_width - 240) // 2, 518, 240, 56),
            text="Ready",
            manager=self.manager,
            container=self.menu_panel
        )
        self.menu_panel.hide()

        # WIN SCREEN LAYOUT
        win_width = 700
        win_height = 600
        win_x = (SCREEN_WIDTH - win_width) // 2 # safer division
        win_y = (SCREEN_HEIGHT - win_height) // 2
        self.win_panel = pygame_gui.elements.UIPanel(
            relative_rect=pg.Rect(win_x, win_y, win_width, win_height),
            starting_height=3,
            manager=self.manager
        )

        self.win_title_label = pygame_gui.elements.UILabel(
            relative_rect=pg.Rect(40, 25, win_width - 80, 60),
            text="Round Complete!",
            manager=self.manager,
            container=self.win_panel,
            object_id="#win_title"
        )

        self.winner_label = pygame_gui.elements.UILabel(
            relative_rect=pg.Rect(60, 100, win_width - 120, 45),
            text="Winner: ",
            manager=self.manager,
            container=self.win_panel,
            object_id="#winner_label"
        )

        self.win_standings_title = pygame_gui.elements.UILabel(
            relative_rect=pg.Rect(60, 165, win_width - 120, 35),
            text="Final Standings",
            manager=self.manager,
            container=self.win_panel,
            object_id="#standings_heading"
        )

        self.win_standing_labels = []
        for player_index in range(8): # mamximum of 8
            self.win_standing_labels.append(
                pygame_gui.elements.UILabel(
                    relative_rect=pg.Rect(80, 210 + player_index * 35, win_width - 160, 32),
                    text=f"{player_index + 1}. ",
                    manager=self.manager,
                    container=self.win_panel,
                    object_id="#standing_row"
                )
            )

        self.win_continue_button = pygame_gui.elements.UIButton(
            relative_rect=pg.Rect((win_width - 220) // 2, 510, 220, 55),
            text="Continue",
            manager=self.manager,
            container=self.win_panel
        )
        self.win_panel.hide()

    def show_map_options(self, map_names):
        maps_path = os.path.join(self.game_dir, "_images", "maps") # get the maps
        self.hide_map_voting()
        self.maps = []

        for button in self.map_vote_buttons: # reset each button
            button.enable()
            button.set_text("")

        valid_map_names = []
        for map_name in map_names[:len(self.map_vote_buttons)]: # make sure it is a .png file
            if os.path.basename(map_name) != map_name or not map_name.lower().endswith(".png"):
                print(f"Ignoring invalid map filename from server: {map_name}")
                continue

            image_path = os.path.join(maps_path, map_name)
            if not os.path.isfile(image_path):
                print(f"Map file sent by server does not exist: {image_path}")
                continue

            valid_map_names.append(map_name) # valid file, add to valid list

        self.maps = valid_map_names
        for button, map_name in zip(self.map_vote_buttons, self.maps):
            image_path = os.path.join(maps_path, map_name)
            image = pg.image.load(image_path).convert_alpha()
            preview = pygame_gui.elements.UIImage( # create a rect overlay above the button
                relative_rect=button.rect.inflate(-8, -8),
                image_surface=image,
                manager=self.manager,
                starting_height=2,
                scale_func=pg.transform.scale
            )
            # keep previews hidden until the server starts voting
            preview.hide()
            self.map_previews.append(preview)

    def start_map_voting(self):
        self.has_voted = False
        self.votes_received = 0
        self.voter_count = len(self.loaded_players) or 1
        self.game_state = "voting"
        self.ready_button.hide()
        self.menu_panel.hide()
        self.info_panel.show()
        self.map_vote_title.show()
        self.map_vote_subtitle.show()

        # show the maps only after voting starts
        for index, button in enumerate(self.map_vote_buttons):
            if index < len(self.maps):
                button.show()
                button.enable()
                self.map_previews[index].show()
            else:
                button.hide()

    def hide_map_voting(self):
        # clear the old map choices before leaving the voting screen
        self.map_vote_title.hide()
        self.map_vote_subtitle.hide()
        for button in self.map_vote_buttons:
            button.hide()
            button.enable()
        for preview in self.map_previews:
            preview.kill()
        self.map_previews.clear()

    def update_lobby_display(self):
        # update the slots and hide unused ones
        player_ids = sorted(self.loaded_players)
        self.lobby_players_title.set_text(
            f"Players in lobby ({len(player_ids)})"
        )

        for index, label in enumerate(self.lobby_player_labels):
            if index < len(player_ids):
                player_id = player_ids[index]
                status = self.player_status.get(player_id, "Waiting")
                if not status.strip():
                    status = "Waiting"
                label.set_text(f"Player {player_id} - {status}")
                label.show()
            else:
                label.set_text("")
                # showing the panel can make every child visible again
                label.hide()

    def update_win_screen(self, leaderboard):
        finish_times = {}
        for row in leaderboard.split(","):
            if "=" not in row:
                continue
            player_id, finish_time = row.split("=", 1)
            try:
                finish_times[int(player_id)] = float(finish_time)
            except ValueError:
                continue

        standings = sorted(finish_times.items(), key=lambda item: item[1])
        if standings:
            winner_id, winner_time = standings[0]
            self.winner_label.set_text(
                f"Winner: Player {winner_id} - {winner_time:g}s"
            )
        else:
            self.winner_label.set_text("No players finished")

        for index, label in enumerate(self.win_standing_labels):
            if index < len(standings):
                player_id, finish_time = standings[index]
                label.set_text(
                    f"{index + 1}. Player {player_id} - {finish_time:g}s"
                )
                label.show()
            else:
                label.set_text("")
                label.hide()

    # ai: efficient way to have multiple text label things for the leaderboard?
    # (gpt-6-luna)

    def update_leaderboard(self, leaderboard):
        finish_times = {}

        for row in leaderboard.split(","): # splits leader board
            if "=" not in row: # if there is no "=", skip because not proper format for whatever reason
                continue

            player_id, seconds = row.split("=", 1) # only split once via the "=", returns player id and seconds
            finish_times[int(player_id)] = float(seconds) # set the finish times, cast it from string

        rows = sorted(
            finish_times.items(),
            key=lambda item: item[1]
        ) # sort the finish times

        while len(self.leaderboard_labels) < len(rows): # repeat until we have populated enough rows
            i = len(self.leaderboard_labels) # simplify
            self.leaderboard_labels.append(pygame_gui.elements.UILabel(
                relative_rect=pg.Rect(20, 65 + i * 32, UI_CENTER_WIDTH - 40, 28), # set posiition
                text="",
                manager=self.manager,
                container=self.center_panel,
                object_id="#standing_row"
            ))

        for rank, (player_id, seconds) in enumerate(rows): # iterate through the rows
            # set the text for each of the labels we made
            # :.2f gets up to thte 2nd decimal place
            self.leaderboard_labels[rank].set_text(
                f"{rank + 1}. Player {player_id}: {str(seconds)}s"
            )

    def load_data(self, map):
        self.game_dir = path.dirname(__file__)
        self.image_dir = path.join(self.game_dir, '_images')

        # sound handling
        self.sound_dir = path.join(self.game_dir, '_audio')
        self.coin_collect = pg.mixer.Sound(path.join(self.sound_dir, "coin_collect.wav"))
        self.map = Map(path.join(self.game_dir, map))

        self.game_save_file = path.join(self.game_dir, "highscore.txt")

        try: # try excpetion blocks help us debug
            with open(self.game_save_file, 'x', encoding = "utf-8") as file:
                file.write("new file") # no file exists? create a new file
            print("file created")
        except FileExistsError:
            print("file already exists")

        with open(self.game_save_file, 'r') as file:
            try:
                self.high_score = int(file.read())
            except:
                self.high_score = 0 # set highscore to 0 if not found
                print("high score set to 0")

    def new(self, map_file="_images/maps/maps_v3.png"): # when we create or start up a new game,
        # use default map for title screen
        # reset the panels before showing the lobby
        self.hide_map_voting()
        self.game_state = "menu" # set game state to menu 
        self.menu_panel.show()
        self.update_lobby_display()
        self.win_panel.hide()
        self.info_panel.hide()
        self.player_info_panel.hide()
        self.menu_start_button.enable()
        self.menu_start_button.set_text("Ready")
        remote_player_ids = [
            player_id
            for player_id in self.loaded_players
            if player_id != self.client_number
        ]

        self.override_end_sent = False
        self.load_data(map_file)
        self.all_sprites = pg.sprite.Group() # group all sprites
        self.all_mobs = pg.sprite.Group() # group all mob
        
        self.all_collectables = pg.sprite.Group() # group all collectable
        self.all_particles = pg.sprite.Group() # group all particles
        
        self.all_walls = pg.sprite.Group() # group all walls
        self.all_no_touch = pg.sprite.Group() # group all non collidables
        self.all_kill_tile = pg.sprite.Group() # group all particles
        self.all_win_tile = pg.sprite.Group() # group all particles

        self.all_mouse_tile = pg.sprite.Group() # group all mouse tile
        # self.camera = Camera(self, 0,0, WHITE)

        for row, tiles in enumerate(self.map.data):
            for col, tile in enumerate(tiles):
                pos = vec(col, row)

                if tile == "0": # wall
                    Wall(self, pos, "grass.png")
                elif tile == "O": # non-collidable wall
                    NoTouchWall(self, pos, "dirt.png")
                elif tile == "K": # kill tile
                    KillTile(self, pos)
                elif tile == "W": # win/goal tile
                    WinTile(self, pos, "win_tile.png")
                elif tile == "C":
                    pass
                    # Collectable(self, col, row, BLUE, 'coin', 1)
                
        # instantiate after the walls to appear ABOVE the walls
        for row, tiles in enumerate (self.map.data):
            for col, tile in enumerate(tiles):
                pos = vec(col, row)

                if tile == "P": # player spawn
                    self.player = Player(self, pos) # instantiate the player
                    self.player.freeze_movement = True
                    self.player_spawn = vec(pos) # set player spawn for respawns
                    # add client id and player to loaded players dict
                    self.loaded_players[self.client_number] = self.player

        for remote_player_id in remote_player_ids:
            self.loaded_players[remote_player_id] = Player(
                self, self.player_spawn, remote=True
            )

        MouseTile(self)

        self.player_status[self.client_number] = " "
        self.update_lobby_display()

        pg.mixer.music.load(path.join(self.sound_dir, "background_music.mp3"))
        pg.mixer.music.play(loops=-1)


    def player_joined(self, new_id):
        if new_id not in self.loaded_players:
            self.loaded_players[new_id] = Player(
                self, self.player_spawn, remote=True
            )

        self.player_status[new_id] = " "

    def handle_network_messages(self):
        if not self.network:
            return

        for message in self.network.get_messages():
            parts = message.split(":") # parse the message as an array
            # parts[0] is the event id
            # check for len to ensure we supplied enough information, prevent error

            match parts[0]:
                # player joined : player who joined
                case "player_joined":
                    self.player_joined(int(parts[1]))
                    self.update_lobby_display()
                case "player_left" if len(parts) == 2:
                    player_id = int(parts[1])
                    player = self.loaded_players.pop(player_id, None)
                    if player is not None:
                        player.kill()
                    self.player_status.pop(player_id, None)
                    self.update_lobby_display()
                # position : player pos : pos x : pos y
                case "position" if len(parts) == 4:
                    player_id = int(parts[1])
                    self.player_joined(player_id)
                    self.loaded_players[player_id].set_remote_position(float(parts[2]), float(parts[3]))
                # coin collected: player who collected : coin id
                case "coin_collected" if len(parts) == 3:
                    player_id = int(parts[1])
                    coin_id = int(parts[2])
                    print(f"Player {player_id} collected coin {coin_id}")
                # chat : player who sent : message
                case "chat" if len(parts) >= 3:
                    player_id = int(parts[1])
                    text = ":".join(parts[2:])
                    print(f"Player {player_id}: {text}")
                # placed : player who placed : object : pos x : pos y
                case "placed" if len(parts) == 5:
                    player_id = int(parts[1])
                    pos = vec(int(float(parts[3])), int(float(parts[4])))
                    Wall(self, pos, parts[2])
                # player readied : player who readied
                case "player_ready" if len(parts) == 2:
                    player_id = int(parts[1])
                    self.player_status[player_id] = "ready" # set to ready
                    self.update_lobby_display()
                    print(self.player_status)
                # player finished : player who finished : time they finished
                case "player_finished" if len(parts) == 3:
                    player_id = int(parts[1])
                    self.player_status[player_id] = "finished"
                    # self.player_finish_times[player_id] = parts[2]
                # updated score : player : score
                case "updated_score" if len(parts) == 3:
                    player_id = int(parts[1])
                    score = int(parts[2])

                    if player_id == self.client_number:
                        self.score = score
                # set status : player : new status
                case "set_status" if len(parts) == 3:
                    self.player_status[int(parts[1])] = parts[2]
                    self.update_lobby_display()
                    if int(parts[1]) == self.client_number:
                        self.menu_start_button.enable()
                        self.menu_start_button.set_text("Ready")
                # server-selected map candidates for this voting round
                case "map_options" if len(parts) == 2:
                    self.show_map_options(parts[1].split(","))
                case "map_voting_started":
                    self.start_map_voting()
                case "vote_progress" if len(parts) == 3:
                    self.votes_received = int(parts[1])
                    self.voter_count = int(parts[2])
                case "map_selected" if len(parts) == 2:
                    if parts[1] not in self.maps:
                        print(f"Server selected an unknown map: {parts[1]}")
                        continue

                    self.hide_map_voting()
                    self.menu_panel.hide()
                    self.new(os.path.join("_images", "maps", parts[1]))
                    self.menu_panel.hide()
                    self.info_panel.show()
                    self.game_state = "placement"
                    self.player.freeze_movement = True
                    self.start_time = pg.time.get_ticks()

                # 3 PHASES: Object selection, placement of object, completion of course

                # game started
                case "game_started":
                    self.game_state = "selection"

                # selection finished
                case "selection_finished":
                    self.game_state = "placement"

                # finished object placed
                case "finished_placement":
                    self.player.freeze_movement = False
                    self.game_state = "playing"
                    self.override_end_sent = False
                    print("fini place")
                    self.start_time = pg.time.get_ticks() # reset start time

                # all players finished course : finish times
                case "all_players_finished":
                    self.center_panel.hide() # hide the center panel
                    self.info_panel.hide()
                    self.player_info_panel.hide()
                    self.update_leaderboard(parts[1]) # update leaderboard via string dict
                    self.win_continue_button.enable() # yes more clicky
                    self.win_continue_button.set_text("Continue")
                    self.win_panel.show() # show win
                    self.update_win_screen(parts[1]) # update win screen aswell
                    self.game_state = "leaderboard" # update game state

                case "leaderboard_finished":
                    self.win_panel.hide() # hide win
                    self.info_panel.show()
                    self.center_panel_start = self.center_panel_end # for movement
                    self.center_panel_end = (self.center_panel_end[0], -UI_CENTER_HEIGHT)
                    self.center_panel_move_time = 0.0
                    self.center_panel_hiding = True
                    self.game_state = "placement" # SWITCH TO SELECTION LATER

                    # reset player
                    self.player.has_won = False
                    self.player.respawn()
                    self.player.freeze_movement = True



            # print(self.player_status)
            
    def run(self):
        self.playing = True
        # each physic step represents 1/upd rate of a second
        physics_step = 1 / PHYSICS_UPDATE_RATE
        # elapsed time in which physics has not been updated yet
        accumulator = 0

        self.start_time = pg.time.get_ticks()

        while self.playing:
            # limits rendering speed and returns milliseconds since prev frame
            frame_time = self.clock.tick(FPS) / 1000
            # time gets added to accumulator, capped at .25 sec
            # to prevent long pause from triggering alot of physics updates
            accumulator += min(frame_time, 0.25)

            self.events()

            # while there is enough time for a physics step
            while accumulator >= physics_step:
                self.current_time = round((pg.time.get_ticks() - self.start_time)/1000, 2)
                if (
                    self.game_state == "playing"
                    and self.current_time >= 120 # 2 minutes
                    and self.network
                    and not self.override_end_sent
                ):
                    self.network.send(f"override_end:{self.client_number}")
                    self.override_end_sent = True
                self.dt = physics_step # set dt to 1/120
                self.update() # upd movement and collisions
                accumulator -= physics_step # subtract time it takes to process
                
                if self.game_state == "leaderboard" or self.center_panel_hiding:
                        if self.center_panel_move_time < self.center_panel_move_duration:
                            self.center_panel_move_time = min(
                                self.center_panel_move_time + frame_time,
                                self.center_panel_move_duration
                            )

                            t = self.center_panel_move_time / self.center_panel_move_duration
                            x = round(self.center_panel_start[0] +
                                    (self.center_panel_end[0] - self.center_panel_start[0]) * t)
                            y = round(self.center_panel_start[1] +
                                    (self.center_panel_end[1] - self.center_panel_start[1]) * t)

                            self.center_panel.set_position((x, y))

            if self.center_panel_hiding and self.center_panel_move_time >= self.center_panel_move_duration:
                self.center_panel.hide()
                self.center_panel_hiding = False

            self.manager.update(self.dt)
            self.draw()


    def events(self):
        for event in pg.event.get():
            self.manager.process_events(event)

            if event.type == pg.QUIT: # input: player QUITs the game
                if (self.score > self.high_score):
                    with open(path.join(self.game_dir, self.game_save_file), 'w') as file:
                        file.write(str(self.score))
                if (self.network): # send player score to network
                    response = self.network.send(
                        f"score:{self.client_number}:{self.score}"
                    )
                    print("Server response:", response)

                if self.playing:
                    self.playing = False # output: game is no longer playign

                self.running = False # output: game is no longer running

            if event.type == pygame_gui.UI_BUTTON_PRESSED:
              if event.ui_element in self.map_vote_buttons:
                    if (
                        self.game_state == "voting"
                        and not self.has_voted
                        and self.network
                    ):
                        # get map index based on the button we pressed
                        map_index = self.map_vote_buttons.index(event.ui_element)
                        if map_index < len(self.maps): # make sure it is within bounds
                            self.network.send(
                                f"vote:{self.client_number}:{self.maps[map_index]}"
                            ) # send vote
                            self.has_voted = True
                            for button in self.map_vote_buttons: # disable all buttons (no more vote)
                                button.disable()
                    continue

              match event.ui_element:
                    case self.menu_start_button:
                        if self.network:
                            self.player_status[self.client_number] = "ready" # set ready up
                            self.update_lobby_display() # update display to show that
                            self.menu_start_button.set_text("Waiting...") # waiting for other players
                            self.menu_start_button.disable() # no more clicky
                            self.network.send(f"ready:{self.client_number}") # ready up to server
                    case self.win_continue_button:
                        if self.network:
                            self.win_continue_button.set_text("Waiting...") # waiting for other
                            self.win_continue_button.disable() # no more clicky
                            self.network.send(f"ready:{self.client_number}") # send ready
                    case self.ready_button:
                        if self.network:
                            self.network.send(f"ready:{self.client_number}")
                    case self.center_panel_next_button:
                        if self.network:
                            self.network.send(f"ready:{self.client_number}")
                

    def draw_text(self, text, size, color, x, y):
        font_name = pg.font.match_font('KG NEXT TO ME') # get font
        font = pg.font.Font(font_name, size) # set font
        text_surface = font.render(text, True, color)
        text_rect =  text_surface.get_rect()
        text_rect.midtop = (x,y)
        self.screen.blit(text_surface, text_rect)

    def update(self):
        self.handle_network_messages()
        self.network_send_timer += self.dt
        # send current position to server every 30 frames
        if self.network and self.network_send_timer >= 1 / 30:
            self.network.send(
                f"position:{self.client_number}:{self.player.pos.x}:{self.player.pos.y}"
            )
            self.network_send_timer = 0
        self.all_sprites.update()

    def draw(self): # higher up draws first
        self.screen.fill(BG_COLOR) # use background color

        self.all_sprites.draw(self.screen) # draw all sprites

        # self.draw_text("Framex per second: " + str(self.clock.get_fps()), 24, WHITE, SCREEN_WIDTH/2, SCREEN_HEIGHT - 50)

        self.client_id_label.set_text(
            f"Client ID: {self.client_number}"
            if self.client_number is not None
            else "Client ID: Offline"
        )
        displayed_time = (
            self.player.final_time
            if self.player.has_won
            else self.current_time
        )
        self.timer_label.set_text(f"Time: {displayed_time:.2f}s")

        # show the HUD panels only during the phases that use them
        in_round = self.game_state in ("selection", "placement", "playing")
        if self.game_state in ("voting", "selection", "placement", "playing"):
            self.info_panel.show()
        else:
            self.info_panel.hide()

        if in_round:
            self.player_info_panel.show()
        else:
            self.player_info_panel.hide()

        self.score_label.set_text(f"Score: {self.score}")

        match self.game_state:
            case "selection":
                self.status_label.set_text("Selection phase")
            case "voting":
                self.status_label.set_text(
                    f"Voting: {self.votes_received}/{self.voter_count}"
                )
            case "placement":
                self.status_label.set_text("Placement phase")
            case "playing":
                self.status_label.set_text("Playing")

        self.manager.draw_ui(self.screen)
        pg.display.flip()

if __name__ == "__main__": # only run if this is the main file
    g = Game()

    while g.running:
        g.new()
        g.run()