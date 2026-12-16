# this file was created by Ethan Dang
# code inspired by Chris Bradfield who was inspired by Notch
# multiplayer code from TechWithTim https://www.techwithtim.net/tutorials/python-online-game-tutorial
# pygame ui https://pygame-gui.readthedocs.io/en/latest/quick_start.html

# AI USAGE
# - making ui fade when in front of player
#   - i dont really know how ui fade works, and it was more of a QOL that helps with sight reading a level
# - making the ui better
#   - i understand how ui and events work, it would just be very time consuming
# - implementing pass and play
#   - essentially the same as how the server works, just locally
# - run_game shortcut
#   - i have no idea what .bat files are
# - interpolation to make online movement smoother
#   - i've heard of interpolation usage in the past but i dont really know how to implement
# - main run() physics frames
#   - i asked ai for a solution for consistent jumps across different frame rates

# import pygame because we are making a game; use pg so it's easier to access
import pygame as pg
import pygame_gui # pygame ui
import os as os
import random as random_module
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
        self.local_player_count = 2
        self.local_player_ids = list(range(1, self.local_player_count + 1))
        self.local_turn_index = 0
        self.local_round_finish_times = {}
        self.local_round_dead = set()
        self.local_scores = {}
        self.local_round_number = 1
        self.local_round_finished = False
        self.local_game_complete = False
        self.local_placement_index = 0
        self.local_placement_active = False
        self.pending_placement_clicks = []
        self.local_placements = []
        self.local_map_votes = []
        self.local_map_voter_index = 0

        self.maps = []
        self.map_previews = []
        self.map_vote_buttons = []
        self.map_vote_labels = []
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

        self.pass_and_play = self.network is None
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
            relative_rect=pg.Rect(50, 126, 360, 35),
            text="Players in lobby",
            manager=self.manager,
            container=self.menu_panel,
            object_id="#lobby_heading"
        )

        self.local_player_remove_button = pygame_gui.elements.UIButton(
            relative_rect=pg.Rect(500, 126, 48, 36),
            text="-",
            manager=self.manager,
            container=self.menu_panel
        )
        self.local_player_add_button = pygame_gui.elements.UIButton(
            relative_rect=pg.Rect(560, 126, 48, 36),
            text="+",
            manager=self.manager,
            container=self.menu_panel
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

        self.mode_toggle_button = pygame_gui.elements.UIButton(
            relative_rect=pg.Rect(70, 518, 270, 56),
            text="",
            manager=self.manager,
            container=self.menu_panel
        )

        self.menu_start_button = pygame_gui.elements.UIButton(
            relative_rect=pg.Rect(360, 518, 270, 56),
            text="Ready",
            manager=self.manager,
            container=self.menu_panel
        )
        self.update_game_mode_display()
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

        # ui for placement to display who's turn it is to place
        placement_width = 560
        placement_height = 300
        self.local_placement_panel = pygame_gui.elements.UIPanel(
            relative_rect=pg.Rect(
                (SCREEN_WIDTH - placement_width) // 2,
                (SCREEN_HEIGHT - placement_height) // 2,
                placement_width,
                placement_height
            ),
            starting_height=4,
            manager=self.manager
        )
        self.local_placement_title = pygame_gui.elements.UILabel(
            relative_rect=pg.Rect(30, 35, placement_width - 60, 60),
            text="Build the Course",
            manager=self.manager,
            container=self.local_placement_panel,
            object_id="#win_title"
        )
        self.local_placement_prompt = pygame_gui.elements.UILabel(
            relative_rect=pg.Rect(40, 110, placement_width - 80, 60),
            text="",
            manager=self.manager,
            container=self.local_placement_panel,
            object_id="#menu_hint"
        )
        self.local_placement_button = pygame_gui.elements.UIButton(
            relative_rect=pg.Rect((placement_width - 240) // 2, 205, 240, 56),
            text="Start Placement",
            manager=self.manager,
            container=self.local_placement_panel
        )
        self.local_placement_panel.hide()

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

            # better you formatting for good map titles
            map_label = pygame_gui.elements.UILabel(
                relative_rect=pg.Rect(
                    button.rect.left + 8,
                    button.rect.bottom - 42,
                    button.rect.width - 16,
                    32
                ),
                text=os.path.splitext(map_name)[0].replace("_", " ").title(),
                manager=self.manager,
                object_id="#map_card_label"
            )
            map_label.change_layer(3)
            self.map_vote_labels.append(map_label)

    # start the map voting (server)
    def start_map_voting(self):
        self.has_voted = False
        self.votes_received = 0
        self.voter_count = (
            self.local_player_count
            if self.pass_and_play
            else len(self.loaded_players) or 1
        )

        # hide most panels
        self.game_state = "voting"
        self.ready_button.hide()
        self.menu_panel.hide()
        self.win_panel.hide()
        self.local_placement_panel.hide()
        self.info_panel.show()
        self.player_info_panel.hide()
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

    def start_local_map_voting(self):
        maps_path = os.path.join(self.game_dir, "_images", "maps")
        map_names = sorted(
            map_name
            for map_name in os.listdir(maps_path)
            if map_name.lower().endswith(".png")
            and os.path.isfile(os.path.join(maps_path, map_name))
        )

        # get the map names via the maps folder, check for .png

        if not map_names:
            # raise flags an error
            raise RuntimeError(f"No map PNG files found in {maps_path}")

        self.local_map_votes.clear()
        self.local_map_voter_index = 0
        map_options = random_module.sample(
            map_names,
            min(len(self.map_vote_buttons), len(map_names))
        )
        self.show_map_options(map_options)
        self.start_map_voting()
        self.map_vote_subtitle.set_text(
            f"Player {self.local_player_ids[0]}, vote "
            f"(1/{self.local_player_count})"
        )

    def record_local_map_vote(self, map_index):
        if (
            not self.pass_and_play
            or self.game_state != "voting"
            or self.local_map_voter_index >= self.local_player_count
            or map_index < 0
            or map_index >= len(self.maps)
        ): # ensure it is in proper state for no errors
            return

        self.local_map_votes.append(self.maps[map_index]) # add vote to votes
        self.local_map_voter_index += 1 # increase
        self.votes_received = self.local_map_voter_index

        # if there are still people who have to vote
        if self.local_map_voter_index < self.local_player_count:
            next_player = self.local_player_ids[self.local_map_voter_index]
            self.map_vote_subtitle.set_text(
                f"Pass to Player {next_player} to vote "
                f"({self.local_map_voter_index + 1}/{self.local_player_count})"
            )
            return

        selected_map = max(
            self.maps,
            key=self.local_map_votes.count
        ) # get map with most votes, if tie it will choose the object with lowest index

        self.hide_map_voting()
        self.new(os.path.join("_images", "maps", selected_map)) # initialize with selected map
        self.menu_panel.hide()
        self.info_panel.show()
        self.start_local_placement()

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
        for label in self.map_vote_labels:
            label.kill()
        self.map_vote_labels.clear()

    def update_lobby_display(self):
        # update the slots and hide unused ones
        if self.pass_and_play:
            player_ids = self.local_player_ids # get all local player ids
            self.lobby_players_title.set_text("Pass & Play players") # change ui
            self.local_player_remove_button.show()
            self.local_player_add_button.show()
            self.local_player_remove_button.enable()
            self.local_player_add_button.enable()
            if self.local_player_count <= 2:
                self.local_player_remove_button.disable()
            if self.local_player_count >= len(self.lobby_player_labels):
                self.local_player_add_button.disable()
        else: # use regular
            player_ids = sorted(self.loaded_players)
            self.lobby_players_title.set_text(
                f"Players in lobby ({len(player_ids)})"
            )
            self.local_player_remove_button.hide()
            self.local_player_add_button.hide()

        for index, label in enumerate(self.lobby_player_labels):
            if index < len(player_ids):
                player_id = player_ids[index]
                if self.pass_and_play: # change text
                    label.set_text(f"Player {player_id} - Local")
                else:
                    status = self.player_status.get(player_id, "Waiting")
                    if not status.strip():
                        status = "Waiting"
                    label.set_text(f"Player {player_id} - {status}")
                label.show()
            else:
                label.set_text("")
                # showing the panel can make every child visible again
                label.hide()

    def update_game_mode_display(self): # change ui stuff
        if self.pass_and_play:
            self.mode_toggle_button.set_text("Mode: Pass & Play")
            self.menu_start_button.set_text("Start Pass & Play")
            self.lobby_hint_label.set_text(
                f"{self.local_player_count} players take turns on this device."
            )
        else:
            self.mode_toggle_button.set_text("Mode: Online")
            self.menu_start_button.set_text("Ready")
            self.lobby_hint_label.set_text(
                "Ready up when you're ready to play."
            )

    def toggle_game_mode(self): # for toggling game modes
        if self.pass_and_play:
            try:
                self.network = Network()
            except OSError as error: # check if can connect to server
                print("Could not connect to server:", error)
                self.lobby_hint_label.set_text(
                    "Server unavailable. Pass & Play is still selected."
                )
                return

            self.client_number = self.network.id # set client number
            self.pass_and_play = False # no pass play
            self.loaded_players.clear() # reset players
            self.player_status.clear()
            if hasattr(self, "player"): # if we have a player, add to loaded player
                self.loaded_players[self.client_number] = self.player
                self.player_status[self.client_number] = " "
        else:
            if self.network: # if we have a netowrk, close it
                self.network.close()
            self.network = None # reset
            self.client_number = None
            self.pass_and_play = True
            self.loaded_players.clear()
            self.player_status.clear()

        self.update_game_mode_display() # update the game mode ui
        self.update_lobby_display() # update the lobby

    # when clicking the add player, basically create a new local player
    def adjust_local_player_count(self, change):
        if not self.pass_and_play:
            return

        self.local_player_count = max(
            2,
            min(len(self.lobby_player_labels), self.local_player_count + change)
        )
        self.local_player_ids = list(range(1, self.local_player_count + 1))
        self.local_scores = {
            player_id: self.local_scores.get(player_id, 0)
            for player_id in self.local_player_ids
        }
        self.update_game_mode_display()
        self.update_lobby_display()

    def start_local_game(self): # reset the local turn times
        self.local_scores = {
            player_id: 0 for player_id in self.local_player_ids
        }
        self.local_round_finish_times.clear()
        self.local_round_dead.clear()
        self.local_round_number = 1
        self.local_turn_index = 0
        self.local_round_finished = False
        self.local_game_complete = False
        self.local_placement_index = 0
        self.local_placement_active = False
        self.pending_placement_clicks.clear()
        self.local_placements.clear()
        self.local_map_votes.clear()
        self.local_map_voter_index = 0
        self.score = 0
        self.new("_images/maps/maps_v3.png")
        self.start_local_map_voting()

    def start_local_placement(self):
        self.game_state = "placement" # change state
        self.local_placement_active = False # reset
        self.pending_placement_clicks.clear()
        self.hide_map_voting()
        self.menu_panel.hide()
        self.win_panel.hide()
        self.player_info_panel.hide()
        self.player.freeze_movement = True
        self.player.has_won = False
        self.player.final_time = 0
        self.current_time = 0
        self.info_panel.show()
        self.local_placement_panel.show() # show ui
        player_id = self.local_player_ids[self.local_placement_index] # set ui
        self.local_placement_title.set_text(f"Player {player_id}: Place a Crate") # update ui
        self.client_id_label.set_text(f"Local Player: {player_id}")
        self.local_placement_prompt.set_text(
            "Click Start Placement to start placing."
        ) # helpful tip
        self.local_placement_button.set_text(
            "Start Placement" if self.local_placement_index == 0 else
            f"Start Player {player_id}"
        ) # tell which player to start placement

    def place_local_crate(self, tile_position): # place the object
        if (
            not self.pass_and_play
            or self.game_state != "placement"
            or not self.local_placement_active
        ): # ensure it is pass and placy, in placement
            return

        Wall(self, tile_position, "crate.png") # place at tile pos
        self.local_placements.append(
            (self.local_player_ids[self.local_placement_index], tile_position)
        ) # add to local placement
        self.local_placement_index += 1 # increase index
        self.local_placement_active = False # set placemen falce
        self.local_placement_panel.hide() # hide panel

        if self.local_placement_index < len(self.local_player_ids): # until everyone has placed
            self.start_local_placement()
        else:
            self.start_local_turn()

    def start_local_turn(self): # reset local turn
        player_id = self.local_player_ids[self.local_turn_index]
        self.menu_panel.hide()
        self.local_placement_panel.hide()
        self.local_placement_active = False
        self.pending_placement_clicks.clear()
        self.player.respawn() # respawn player
        self.player.has_won = False # reset
        self.player.final_time = 0
        self.player.freeze_movement = False
        self.score = self.local_scores[player_id]
        self.current_time = 0
        self.start_time = pg.time.get_ticks()
        self.game_state = "playing"
        self.win_panel.hide()
        self.client_id_label.set_text(f"Local Player: {player_id}")

    def finish_local_turn(self): # local turn finished, handles alot of the server stuff on mian
        if not self.pass_and_play or self.local_round_finished:
            return

        player_id = self.local_player_ids[self.local_turn_index]
        if player_id in self.local_round_finish_times:
            return

        self.local_round_finish_times[player_id] = min(
            self.current_time,
            ROUND_TIME_LIMIT
        )

        self.player.final_time = self.local_round_finish_times[player_id]
        self.player.has_won = True
        self.player.freeze_movement = True
        self.game_state = "leaderboard"
        self.menu_panel.hide()
        self.local_placement_panel.hide()
        self.win_panel.show()
        self.info_panel.hide()
        self.player_info_panel.hide()

        if self.local_turn_index < len(self.local_player_ids) - 1:
            self.update_local_leaderboard()
            next_player = self.local_player_ids[self.local_turn_index + 1]
            self.win_title_label.set_text(f"Player {player_id} finished!")
            self.winner_label.set_text(f"Pass the controls to Player {next_player}")
            self.win_standings_title.set_text("Times so far")
            self.win_continue_button.set_text(f"Start Player {next_player}")
        else:
            self.finish_local_round()

        self.win_continue_button.enable()

    # finish via a death, basically the same as finish local turn but for death
    def finish_local_death(self):
        if (
            not self.pass_and_play
            or self.game_state != "playing"
            or self.local_round_finished
        ):
            return

        player_id = self.local_player_ids[self.local_turn_index]
        if (
            player_id in self.local_round_finish_times
            or player_id in self.local_round_dead
        ):
            return

        self.local_round_dead.add(player_id)
        self.player.freeze_movement = True
        self.player.vel = vec(0, 0)
        self.player.acc = vec(0, 0)

        if self.local_turn_index == len(self.local_player_ids) - 1:
            self.finish_local_round()
            return

        next_player = self.local_player_ids[self.local_turn_index + 1]
        self.game_state = "leaderboard"
        self.menu_panel.hide()
        self.local_placement_panel.hide()
        self.info_panel.hide()
        self.player_info_panel.hide()
        self.update_local_leaderboard()
        self.win_title_label.set_text(f"Player {player_id} died!")
        self.winner_label.set_text(f"Pass the controls to Player {next_player}")
        self.win_standings_title.set_text("Times so far")
        self.win_continue_button.set_text(f"Start Player {next_player}")
        self.win_continue_button.enable()
        self.win_panel.show()

    def start_local_round(self):
        self.local_round_number += 1
        self.local_round_finish_times.clear()
        self.local_round_dead.clear()
        self.local_turn_index = 0
        self.local_round_finished = False
        self.local_placement_index = 0
        self.local_placement_active = False
        self.pending_placement_clicks.clear()
        self.local_placements.clear()
        self.player.respawn()
        self.player.has_won = False
        self.player.freeze_movement = True
        self.current_time = 0
        self.start_local_placement()

    def finish_local_round(self):
        self.game_state = "leaderboard"
        self.player.freeze_movement = True
        self.menu_panel.hide()
        self.local_placement_panel.hide()
        self.info_panel.hide()
        self.player_info_panel.hide()
        self.win_panel.show()
        standings = sorted(
            self.local_round_finish_times.items(),
            key=lambda result: (result[1], result[0])
        )
        for player_id in self.local_player_ids:
            if player_id in self.local_round_finish_times:
                self.local_scores[player_id] += POINTS_PER_FINISH

        if standings:
            fastest_player = standings[0][0]
            reward = (
                POINTS_PER_ONLY_FINISHER
                if len(standings) == 1
                else POINTS_PER_FINISHED_FIRST
            )
            self.local_scores[fastest_player] += (
                reward - POINTS_PER_FINISH
            )

        self.local_round_finished = True
        self.local_game_complete = any(
            score >= POINTS_TO_WIN for score in self.local_scores.values()
        )
        self.update_local_leaderboard()
        if self.local_game_complete:
            winner_id = max(
                self.local_scores,
                key=self.local_scores.get
            )
            self.win_title_label.set_text(f"Player {winner_id} Wins!")
            self.winner_label.set_text(
                f"Reached {self.local_scores[winner_id]} points"
            )
            self.win_continue_button.set_text("Return to Lobby")
        else:
            leader_id = max(
                self.local_scores,
                key=self.local_scores.get
            )
            if not self.local_round_finish_times:
                self.win_title_label.set_text("All players died")
                self.winner_label.set_text("No one finished this round")
            else:
                self.win_title_label.set_text(
                    f"Round {self.local_round_number} Leaderboard"
                )
                self.winner_label.set_text(
                    f"Player {leader_id} leads with "
                    f"{self.local_scores[leader_id]} points"
                )
            self.win_standings_title.set_text("Final Standings")
            self.win_continue_button.set_text("Next Round")

    def update_local_leaderboard(self):
        standings = sorted(
            self.local_round_finish_times.items(),
            key=lambda result: (result[1], result[0])
        )
        for index, label in enumerate(self.win_standing_labels):
            if index < len(standings):
                player_id, finish_time = standings[index]
                score = self.local_scores[player_id]

                label.set_text(
                    f"{index + 1}. Player {player_id} - "
                    f"{finish_time:.2f}s : {score} pts"
                )
                label.show()
            else:
                label.set_text("")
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
            self.win_title_label.set_text("Round Complete!")
            winner_id, winner_time = standings[0]
            self.winner_label.set_text(
                f"Winner: Player {winner_id} - {winner_time:g}s"
            )
        else:
            self.win_title_label.set_text("Round Complete!")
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

    # show network leaderboard
    def show_network_leaderboard(self, leaderboard, all_players_died=False):
        self.center_panel.hide()
        self.info_panel.hide()
        self.player_info_panel.hide()
        self.update_leaderboard(leaderboard)
        self.win_continue_button.enable()
        self.win_continue_button.set_text("Continue")
        self.win_panel.show()
        self.update_win_screen(leaderboard)
        if all_players_died:
            self.win_title_label.set_text("All players died")
            self.winner_label.set_text("No one finished this round")
        self.game_state = "leaderboard"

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
        self.local_placement_panel.hide()
        self.local_placement_active = False
        self.game_state = "menu" # set game state to menu 
        self.menu_panel.show()
        self.update_lobby_display()
        self.win_panel.hide()
        self.info_panel.hide()
        self.player_info_panel.hide()
        self.menu_start_button.enable()
        self.update_game_mode_display()
        remote_player_ids = [
            player_id
            for player_id in self.loaded_players
            if not self.pass_and_play and player_id != self.client_number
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
                    if not self.pass_and_play:
                        self.loaded_players[self.client_number] = self.player

        for remote_player_id in remote_player_ids:
            self.loaded_players[remote_player_id] = Player(
                self, self.player_spawn, remote=True
            )

        MouseTile(self)

        if not self.pass_and_play:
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
        if not self.network or self.pass_and_play:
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
                    if player_id not in self.loaded_players:
                        continue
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
                case "player_status" if len(parts) == 3:
                    self.player_status[int(parts[1])] = parts[2]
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
                    elapsed = float(parts[1]) if len(parts) == 2 else 0.0
                    self.current_time = elapsed
                    self.start_time = pg.time.get_ticks() - int(elapsed * 1000)

                # all players finished course : finish times
                case "all_players_finished":
                    leaderboard = parts[1] if len(parts) > 1 else ""
                    self.show_network_leaderboard(leaderboard)

                case "all_players_died":
                    self.show_network_leaderboard("", all_players_died=True)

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
                    and not self.pass_and_play
                    and not self.override_end_sent
                ):
                    self.network.send(f"override_end:{self.client_number}")
                    self.override_end_sent = True
                elif (
                    self.pass_and_play
                    and self.game_state == "playing"
                    and self.current_time >= ROUND_TIME_LIMIT
                ):
                    self.finish_local_turn()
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

            # handle clicks on the main instead of sprite
            if (
                event.type == pg.MOUSEBUTTONDOWN
                and event.button == 1
                and self.game_state == "placement"
            ):
                visible_panels = (
                    self.info_panel,
                    self.player_info_panel,
                    self.center_panel,
                    self.menu_panel,
                    self.win_panel,
                    self.local_placement_panel
                )
                if not any( # if the panel is visible and there is a collide point
                    panel.visible and panel.rect.collidepoint(event.pos)
                    for panel in visible_panels
                ): # add pending placement pos if none
                    self.pending_placement_clicks.append(event.pos)

            if event.type == pg.QUIT: # input: player QUITs the game
                if (self.score > self.high_score):
                    with open(path.join(self.game_dir, self.game_save_file), 'w') as file:
                        file.write(str(self.score))
                if self.network and not self.pass_and_play: # send player score to network
                    response = self.network.send(
                        f"score:{self.client_number}:{self.score}"
                    )
                    print("Server response:", response)

                if self.playing:
                    self.playing = False # output: game is no longer playign

                self.running = False # output: game is no longer running

            if event.type == pygame_gui.UI_BUTTON_PRESSED:
              if event.ui_element in self.map_vote_buttons:
                    if self.game_state == "voting":
                        map_index = self.map_vote_buttons.index(event.ui_element)
                        if self.pass_and_play:
                            self.record_local_map_vote(map_index)
                        elif not self.has_voted and self.network and map_index < len(self.maps):
                            self.network.send(
                                f"vote:{self.client_number}:{self.maps[map_index]}"
                            ) # send vote
                            self.has_voted = True
                            for button in self.map_vote_buttons: # disable all buttons (no more vote)
                                button.disable()
                    continue

              match event.ui_element:
                    case self.menu_start_button:
                        if self.pass_and_play: # pass play
                            self.start_local_game() # start game
                        elif self.network:
                            self.player_status[self.client_number] = "ready" # set ready up
                            self.update_lobby_display() # update display to show that
                            self.menu_start_button.set_text("Waiting...") # waiting for other players
                            self.menu_start_button.disable() # no more clicky
                            self.network.send(f"ready:{self.client_number}") # ready up to server
                    case self.win_continue_button:
                        if self.pass_and_play:
                            if self.local_round_finished and self.local_game_complete:
                                self.new("_images/maps/maps_v3.png") # main menu background
                            elif self.local_round_finished: # round finished
                                self.start_local_round() # start next round (eg. round 1 -> round 2)
                            else:
                                self.local_turn_index += 1
                                self.start_local_turn() # next turn (eg. p1 -> p2)
                        elif self.network:
                            self.win_continue_button.set_text("Waiting...") # waiting for other
                            self.win_continue_button.disable() # no more clicky
                            self.network.send(f"ready:{self.client_number}") # send ready
                    case self.mode_toggle_button:
                        self.toggle_game_mode() # toggle
                    case self.local_placement_button:
                        if (
                            self.pass_and_play # only for pass and play
                            and self.game_state == "placement" # state has to be placement
                            and not self.local_placement_active # not already active
                        ):
                            self.local_placement_active = True # set placement active, allow mouse plcement
                            self.local_placement_panel.hide() # hide panel
                    case self.local_player_add_button:
                        self.adjust_local_player_count(1) # add player to local
                    case self.local_player_remove_button:
                        self.adjust_local_player_count(-1) # remove player from local
                    case self.ready_button:
                        if self.network:
                            self.network.send(f"ready:{self.client_number}") # if we have network, send ready
                    case self.center_panel_next_button: # for leaderboard
                        if self.network:
                            self.network.send(f"ready:{self.client_number}") # ready up to server
                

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
        if self.network and not self.pass_and_play and self.network_send_timer >= 1 / 30:
            self.network.send(
                f"position:{self.client_number}:{self.player.pos.x}:{self.player.pos.y}"
            )
            self.network_send_timer = 0
        self.all_sprites.update()

    def draw(self): # higher up draws first
        self.screen.fill(BG_COLOR) # use background color

        self.all_sprites.draw(self.screen) # draw all sprites

        # self.draw_text("Framex per second: " + str(self.clock.get_fps()), 24, WHITE, SCREEN_WIDTH/2, SCREEN_HEIGHT - 50)

        if self.pass_and_play and hasattr(self, "player"):
            self.client_id_label.set_text(
                f"Local Player: {self.local_player_ids[self.local_turn_index]}"
            )
        else:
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

        show_player_info = in_round and (
            not self.pass_and_play or self.game_state == "playing"
        )
        if show_player_info:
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
                self.status_label.set_text(
                    "You died - waiting for round" if self.player.has_died
                    else "Playing"
                )

        # bool determining if we have player is playing and if it is touching the panel

        # chat gpt help
        fade_info_panel = (
            hasattr(self, "player")
            and self.game_state in ("voting", "selection", "placement", "playing")
            and self.player.rect.colliderect(self.info_panel.rect)
        )
        panel_alpha = 15 if fade_info_panel else 255 # in line set
        panel_rect = self.info_panel.rect.clip(self.screen.get_rect())
        panel_underlay = (
            self.screen.subsurface(panel_rect).copy()
            if fade_info_panel
            else None
        )

        self.manager.draw_ui(self.screen)
        if panel_underlay is not None:
            panel_layer = self.screen.subsurface(panel_rect).copy()
            panel_layer.set_alpha(panel_alpha)
            self.screen.blit(panel_underlay, panel_rect.topleft)
            self.screen.blit(panel_layer, panel_rect.topleft)
        pg.display.flip()

if __name__ == "__main__": # only run if this is the main file
    g = Game()

    while g.running:
        g.new()
        g.run()