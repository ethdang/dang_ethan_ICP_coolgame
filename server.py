import os
import random
import math
import socket # socket allows communication over a network
import time
from collections import Counter
from _thread import * # thread lets the server have multple clients
import sys
from threading import RLock
from settings import *

'''
    Server recieves messages from client and broadcasts to other clients

    Client sends input/event
            ↓
    Server validates and updates game_state
            ↓
    Server broadcasts the updated result
            ↓
    Clients update their local display
'''
server = "127.0.0.1" # server ip address (my computer)
# server = "0.0.0.0" # run on same wifi
port = 5555

# create a raw socket
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

try: # try to bind the server to the server and port
    s.bind((server, port))
except socket.error as e: # error
    print(f"Could not bind server: {e}")
    raise

# wait for connections, if we have at least 2 connections, we can start
s.listen(2)
print("Waiting for a connection, Server Started")

next_client_id = 1
clients = []
player_data = {}
finish_times = {}
# keep state changes from overlapping between client threads
map_vote_lock = RLock()
maps_directory = os.path.join(os.path.dirname(__file__), "_images", "maps") # map folder

# get maps from that folder
available_maps = sorted(
    filename
    for filename in os.listdir(maps_directory)
    if filename.lower().endswith(".png")
    and os.path.isfile(os.path.join(maps_directory, filename))
)

# no maps
if not available_maps:
    raise RuntimeError(f"No map PNG files found in {maps_directory}")


game_state = {
    "phase": "waiting",  # waiting, voting, placement, playing, leaderboard
    "level": 1,
    "players": {},
    "walls": [],
    "collected_coins": [],
    "map": [],
    "round_started_at": None
}


# choose map if voting is complete
def choose_map_if_voting_complete():
    players = game_state["players"]
    # wait until every connected player has submitted a vote
    if (
        game_state["phase"] != "voting"
        or not players
        or any(player["voted_map"] is None for player in players.values())
    ):
        return None

    # get votes for each map
    votes = Counter(player["voted_map"] for player in players.values())

    # get highest
    highest_vote_count = max(votes.values())

    # collect all maps tied for the most votes
    winning_maps = [
        map_name
        for map_name, vote_count in votes.items()
        if vote_count == highest_vote_count
    ]

    # choose randomly if there is a tie
    selected_map = random.choice(winning_maps)
    game_state["phase"] = "placement"
    return selected_map


def record_player_finish(client_id, finish_time, conn):
    # collect messages here so they can be broadcast after releasing the lock
    outgoing = []
    with map_vote_lock:  # prevent multiple clients from changing server data at the same time
        player = game_state["players"].get(client_id)
        if ( # check that there is a player that hasnt finished and in the playing state
            player is None
            or game_state["phase"] != "playing"
            or player["finished"]
        ):
            return outgoing

        player["finished"] = True # set the player as finished
        player["finish_time"] = finish_time # set their finish time
        player["score"] += POINTS_PER_FINISH # increment score
        finish_times[client_id] = finish_time # add to finish times

        # the second value excludes the player who sent this event
        outgoing.append((f"player_finished:{client_id}:{finish_time}", conn))

        players = game_state["players"]
        if all(current_player["finished"] for current_player in players.values()): # all player finished
            game_state["phase"] = "leaderboard" # leaderboard phase
            game_state["round_started_at"] = None # time round started to none
            fastest_client_id = min(
                players,
                key=lambda player_id: players[player_id]["finish_time"]
            ) # get fastest client from fastest times

            # some points may have already been added by the POINTS_PER_FINISH
            players[fastest_client_id]["score"] += POINTS_PER_FINISHED_FIRST - POINTS_PER_FINISH

            # create a leaderboard string using join to format a dictionary as string
            leaderboard = ",".join(
                f"{player_id}={current_player['finish_time']}"
                for player_id, current_player in players.items()
            )

            # send the final leaderboard to everyone
            outgoing.append((f"all_players_finished:{leaderboard}", None))

            # for each player, update their score
            for player_id, finished_player in players.items():
                outgoing.append(
                    (f"updated_score:{player_id}:{finished_player['score']}", None)
                )
                outgoing.append((f"player_status:{player_id}:finished", None))
                finished_player["finished"] = False

    return outgoing


def end_round_after_timeout(client_id):
    # use the same outgoing-message format as the normal finish handler
    outgoing = []
    with map_vote_lock: # prevent multiple clients from changing server data at the same time
        player = game_state["players"].get(client_id)
        round_started_at = game_state["round_started_at"]
        if (
            player is None
            or game_state["phase"] != "playing"
            or round_started_at is None
            or time.monotonic() - round_started_at < ROUND_TIME_LIMIT
        ): # use time monotonic as a reliable server clock for chekcing round time limit
            return outgoing

        game_state["phase"] = "leaderboard" # update phase
        game_state["round_started_at"] = None
        players = game_state["players"]
        finishers = [
            player_id
            for player_id, current_player in players.items()
            if current_player["finished"]
        ] # get all those who finished

        for player_id, current_player in players.items():
            if not current_player["finished"]:
                # players who did not finish get the time limit as their time
                current_player["finished"] = True # update values for ecah player
                current_player["finish_time"] = float(ROUND_TIME_LIMIT)
                finish_times[player_id] = float(ROUND_TIME_LIMIT)

        if finishers: # if we have at least one finisher (dict is not empty)
            if finishers.count() == 1:
                finishers[0]["score"] += POINTS_PER_ONLY_FINISHER
            else:
                fastest_client_id = min(
                    finishers,
                    key=lambda player_id: players[player_id]["finish_time"]
                )
                # get the fastest player and increase score
                players[fastest_client_id]["score"] += POINTS_PER_FINISHED_FIRST

        leaderboard = ",".join(
            f"{player_id}={current_player['finish_time']}"
            for player_id, current_player in players.items()
        ) # get dict as leaderboard string

        # None means this event should be sent to every connected player
        outgoing.append((f"all_players_finished:{leaderboard}", None))
        # queue the broadcast message
        
        for player_id, finished_player in players.items():
            outgoing.append(
                (f"updated_score:{player_id}:{finished_player['score']}", None)
            )
            outgoing.append((f"player_status:{player_id}:finished", None))
            finished_player["finished"] = False

    return outgoing


def threaded_client(conn, client_id): # client id is the client who sent
    while True:
        try:
            data = conn.recv(2048) # recieve data, maximum amt of byte 2048
            if not data: # did not recieve, client most likely disconnected
                print("Disconnected") 
                break
            for message in data.decode("utf-8").splitlines(): 
                parts = message.split(":")
                # handle some messages to store in server

                # check for client_id because we store data by the id
                # player is ready

                # ensure that we have the message and client id

                if len(parts) < 2:
                    continue

                # set the message client id carefully
                try:
                    message_client_id = int(parts[1])
                except ValueError:
                    continue

                # make sure that the player who sent the message was not our client id
                # dont read messages we sent
                if message_client_id != client_id:
                    continue

                match parts[0]:
                    case "ready":
                        outgoing = [(f"player_ready:{client_id}", conn)]
                        with map_vote_lock:
                            player = game_state["players"].get(client_id)
                            if player is None or game_state["phase"] not in (
                                "waiting",
                                "leaderboard"
                            ):
                                continue

                            player["ready"] = True
                            if all(p["ready"] for p in game_state["players"].values()):
                                phase_before_ready = game_state["phase"]
                                for player_id, ready_player in game_state["players"].items():
                                    ready_player["ready"] = False
                                    ready_player["voted_map"] = None
                                    ready_player["finished"] = False
                                    ready_player["finish_time"] = None
                                    ready_player["has_placed"] = False
                                    outgoing.append((f"set_status:{player_id}: ", None))

                                finish_times.clear()
                                if phase_before_ready == "waiting":
                                    # pick the same map options for every player
                                    game_state["map"] = random.sample(
                                        available_maps,
                                        min(3, len(available_maps))
                                    )
                                    game_state["phase"] = "voting"
                                    outgoing.extend([
                                        (f"map_options:{','.join(game_state['map'])}", None),
                                        ("map_voting_started", None),
                                        (f"vote_progress:0:{len(game_state['players'])}", None)
                                    ])
                                else:
                                    # after the leaderboard, continue with the chosen map
                                    game_state["phase"] = "placement"
                                    outgoing.append(("leaderboard_finished", None))

                        # send queued events after releasing the state lock
                        for outgoing_message, excluded_client in outgoing:
                            broadcast(outgoing_message, exclude=excluded_client)
                        continue # skip other broadcast message
                    case "vote" if len(parts) == 3:
                        with map_vote_lock: # make sure only one vote signal is handled at a time
                            player = game_state["players"].get(client_id)

                            # confirm that the player is real
                            if (
                                player is None
                                or game_state["phase"] != "voting"
                                or parts[2] not in game_state["map"]
                                or player["voted_map"] is not None
                            ):
                                continue
                            # get voted map
                            player["voted_map"] = parts[2]

                            # update votes
                            votes_received = sum(
                                1 for current_player in game_state["players"].values()
                                if current_player["voted_map"] is not None
                            )

                            # update voter count
                            voter_count = len(game_state["players"])

                            # select a map once every connected player has voted
                            selected_map = choose_map_if_voting_complete()

                        # tell clients how many votes have been received
                        broadcast(f"vote_progress:{votes_received}:{voter_count}")

                        # start the round on the winning map once voting is complete
                        if selected_map is not None:
                            broadcast(f"map_selected:{selected_map}")
                        continue
                    case "map_options" | "map_voting_started" | "vote_progress" | "map_selected":
                        continue
                    # player finished course
                    case "finished":
                        try:
                            finish_time = float(parts[2])
                        except (IndexError, ValueError):
                            continue
                        if not math.isfinite(finish_time) or finish_time < 0:
                            continue

                        # broadcast finish and leaderboard updates after state changes
                        for outgoing_message, excluded_client in record_player_finish(
                            client_id,
                            finish_time,
                            conn
                        ):
                            broadcast(outgoing_message, exclude=excluded_client)
                        continue # skip other broadcast message
                    case "override_end" if len(parts) == 2:
                        # only the first valid timeout request will produce messages
                        for outgoing_message, excluded_client in end_round_after_timeout(
                            client_id
                        ):
                            broadcast(outgoing_message, exclude=excluded_client)
                        continue

                    case "placed":
                        game_state["players"][client_id]["has_placed"] = True
                        broadcast(f"player_status:{client_id}:{"finished_placement"}")

                        done_placed = 0
                        for player in game_state["players"].values(): # check if all players have placed
                            if player["has_placed"]:
                                done_placed += 1

                        if done_placed == len(game_state["players"]): 
                            for player in game_state["players"].values(): # check if all players have placed
                                if player["has_placed"]:
                                    player["has_placed"] = False

                            game_state["phase"] = "playing"
                            game_state["round_started_at"] = time.monotonic()
                            broadcast("finished_placement")

                        # dont continue because we still want the wall to be placed

                    # handle score to basically ignore sending it back to the player who sent whilst updating game state
                    case "score" if len(parts) == 3:
                        game_state["players"][client_id]["score"] = int(parts[2])
                        broadcast(
                            f"updated_score:{client_id}:{parts[2]}",
                            exclude=conn
                        )
                        continue

                broadcast(message, exclude=conn) # broadcast data to excluding the sender
        except Exception as error:
            print(f"Client {client_id} error:", error)
            break
    # remove data for the client that disconnected
    with map_vote_lock:
        game_state["players"].pop(client_id, None)
        votes_received = sum(
            1 for player in game_state["players"].values()
            if player["voted_map"] is not None
        )
        voter_count = len(game_state["players"])
        if not voter_count and game_state["phase"] == "voting":
            game_state["phase"] = "waiting"
            game_state["map"] = []
            selected_map = None
        else:
            selected_map = choose_map_if_voting_complete()

    if voter_count and game_state["phase"] == "voting":
        broadcast(f"vote_progress:{votes_received}:{voter_count}")
    if selected_map is not None:
        broadcast(f"map_selected:{selected_map}")

    print(f"{client_id} lost connection")

    if conn in clients:
        clients.remove(conn) # remove clients
    broadcast(f"player_left:{client_id}") # broadcast amount of players in event that they leave
    conn.close() # close connection

def broadcast(message, exclude=None):
    for client in clients[:]:
        if client is exclude:
            continue # skip excluded clients (one who sent the data)
        try: # send data to all clients except excluded
            client.sendall((message + "\n").encode())
        except socket.error:
            clients.remove(client) # remove client if they cannot recieve

while True:
    conn, addr = s.accept() # wait for client
    print("Connected to:", addr)
    with map_vote_lock:
        client_id = next_client_id # set client id to be +1 from previous
        next_client_id += 1

        clients.append(conn)
        # add empty player data to new player
        game_state["players"][client_id] = {
            "ready": False,
            "finished": False,
            "finish_time": None,
            "score" : 0,
            "has_placed": False, # has the player placed their object yet
            "voted_map": None
        }

    conn.sendall((str(client_id) + "\n").encode())
    for existing_client_id in range(1, client_id):
        conn.sendall((f"player_joined:{existing_client_id}\n").encode())
        conn.sendall((f"player_status:{client_id}:{" "}\n").encode())
    voting_progress_message = None
    with map_vote_lock:
        if game_state["phase"] == "voting":
            conn.sendall(
                (f"map_options:{','.join(game_state['map'])}\n").encode()
            )
            votes_received = sum(
                1 for player in game_state["players"].values()
                if player["voted_map"] is not None
            )
            conn.sendall(b"map_voting_started\n")
            voting_progress_message = (
                f"vote_progress:{votes_received}:{len(game_state['players'])}"
            )
    broadcast(f"player_joined:{client_id}")
    broadcast(f"player_status:{client_id}:{" "}")
    if voting_progress_message is not None:
        broadcast(voting_progress_message)

    # start client thread
    start_new_thread(threaded_client, (conn, client_id))
