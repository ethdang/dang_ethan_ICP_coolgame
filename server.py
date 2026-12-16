import os
import random
import math
import socket # socket allows communication over a network
import time
from collections import Counter
from _thread import * # thread lets the server have multple clients
import sys
from threading import RLock, Timer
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
    game_state["selected_map"] = selected_map
    return selected_map


def complete_round_if_resolved(players, outgoing):
    if not players or any(
        not player["finished"] and not player["dead"]
        for player in players.values()
    ): # make sure there are players and all have finished or died
        return

    game_state["phase"] = "leaderboard" # set next phase
    game_state["round_started_at"] = None # time round started to none
    finishers = [
        player_id
        for player_id, player in players.items()
        if player["finished"]
    ] # add finishers

    if finishers:
        fastest_client_id = min(
            finishers,
            key=lambda player_id: players[player_id]["finish_time"]
        ) # get fastest client from fastest times

        # Some points may have already been added by POINTS_PER_FINISH.
        reward = (
            POINTS_PER_ONLY_FINISHER
            if len(finishers) == 1
            else POINTS_PER_FINISHED_FIRST
        )
        players[fastest_client_id]["score"] += reward - POINTS_PER_FINISH
        # create a leaderboard string using join to format a dictionary as string
        leaderboard = ",".join(
            f"{player_id}={players[player_id]['finish_time']}"
            for player_id in finishers
        )
        # send the final leaderboard to everyone
        outgoing.append((f"all_players_finished:{leaderboard}", None))
    else:
        outgoing.append(("all_players_died", None))

    # for each player, update their score
    for player_id, player in players.items():
        outgoing.append((f"updated_score:{player_id}:{player['score']}", None))
        status = "dead" if player["dead"] else "finished" # inline variable assignment
        outgoing.append((f"player_status:{player_id}:{status}", None))


def record_player_finish(client_id, finish_time, conn):
    # collect messages here so they can be broadcast after releasing the lock
    outgoing = []
    with map_vote_lock:  # prevent multiple clients from changing server data at the same time
        player = game_state["players"].get(client_id)
        if ( # check that there is a player that hasnt finished and in the playing state
            player is None
            or game_state["phase"] != "playing"
            or player["finished"]
            or player["dead"]
        ):
            return outgoing

        player["finished"] = True  # set the player as finished
        player["finish_time"] = finish_time
        player["score"] += POINTS_PER_FINISH  # increment score
        finish_times[client_id] = finish_time  # add to finish times

        # the second value excludes the player who sent this event
        outgoing.append((f"player_finished:{client_id}:{finish_time}", conn))
        complete_round_if_resolved(game_state["players"], outgoing)

    return outgoing


def record_player_death(client_id):
    outgoing = []
    with map_vote_lock:
        player = game_state["players"].get(client_id)
        if (
            player is None
            or game_state["phase"] != "playing"
            or player["finished"]
            or player["dead"]
        ):
            return outgoing

        player["dead"] = True
        outgoing.append((f"player_status:{client_id}:dead", None))
        complete_round_if_resolved(game_state["players"], outgoing)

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

        # a finish already earned the base point, only add difference
        if finishers:
            fastest = min(finishers, key=lambda pid: players[pid]["finish_time"])
            reward = POINTS_PER_ONLY_FINISHER if len(finishers) == 1 else POINTS_PER_FINISHED_FIRST
            players[fastest]["score"] += reward - POINTS_PER_FINISH

        leaderboard = ",".join(
            f"{pid}={players[pid]['finish_time']}" for pid in finishers
        )

        # None means this event should be sent to every connected player
        outgoing.append((f"all_players_finished:{leaderboard}", None))
        # queue the broadcast message
        
        for player_id, finished_player in players.items():
            outgoing.append(
                (f"updated_score:{player_id}:{finished_player['score']}", None)
            )
            status = "dead" if finished_player["dead"] else "finished"
            outgoing.append((f"player_status:{player_id}:{status}", None))
            finished_player["finished"] = False

    return outgoing


def expire_round(started):
    # a client clock can reach zero slightly before the server clock,
    # so the server timer makes the final timeout decision
    with map_vote_lock:
        # Ignore stale timers and timers fired after the round has ended
        # or when no players remain.
        if game_state["round_started_at"] != started or not game_state["players"]:
            return

        # process the timeout and broadcast each returned message to the
        # specified players
        for message, exclude in end_round_after_timeout(next(iter(game_state["players"]))):
            broadcast(message, exclude)


def start_if_placed():
    # read the placement state once so all checks use the same snapshot
    players = game_state["players"]
    if game_state["phase"] == "placement" and players and all(
        player["has_placed"] for player in players.values()
    ):
        # move the round into play and start a server-side timeout timer
        game_state["phase"] = "playing"
        game_state["round_started_at"] = time.monotonic()
        # capture the round's start time so old timers cannot expire a newer round
        timer = Timer(ROUND_TIME_LIMIT, expire_round, args=(game_state["round_started_at"],))
        # let the timer run without preventing the server from shutting down
        # mark as daemon thread, meaning it will not keep the server alive after main program exits
        timer.daemon = True
        timer.start()
        # notify all clients that placement is complete and play can begin
        broadcast("finished_placement")


def threaded_client(conn, client_id):
    pending = b"" # client id is the client who sent
    while True:
        try:
            data = conn.recv(2048) # recieve data, maximum amt of byte 2048
            if not data: # did not recieve, client most likely disconnected
                print("Disconnected") 
                break
            pending += data
            *lines, pending = pending.split(b"\n")
            for line in lines:
                message = line.decode("utf-8")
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
                                    ready_player["dead"] = False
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
                    case "died" if len(parts) == 2:
                        for outgoing_message, excluded_client in record_player_death(
                            client_id
                        ):
                            broadcast(outgoing_message, exclude=excluded_client)
                        continue
                    case "override_end" if len(parts) == 2:
                        # only the first valid timeout request will produce messages
                        for outgoing_message, excluded_client in end_round_after_timeout(
                            client_id
                        ):
                            broadcast(outgoing_message, exclude=excluded_client)
                        continue

                    case "placed" if len(parts) == 5:
                        with map_vote_lock:
                            player = game_state["players"][client_id]
                            if game_state["phase"] != "placement" or player["has_placed"]:
                                continue
                            player["has_placed"] = True
                            game_state["walls"].append(message)
                            broadcast(message, exclude=conn)
                            start_if_placed()
                        continue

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
        finish_times.pop(client_id, None)
        if not voter_count:
            game_state["walls"].clear()
            game_state["round_started_at"] = None
            game_state["phase"] = "waiting"
            game_state["map"] = []
            selected_map = None
        else:
            selected_map = choose_map_if_voting_complete()
            start_if_placed()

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
            pass  # The receiving thread owns disconnect cleanup.

while True:
    conn, addr = s.accept() # wait for client
    print("Connected to:", addr)
    with map_vote_lock:
        client_id = next_client_id # set client id to be +1 from previous
        next_client_id += 1

        # send the ID first, then replay the current match before live broadcasts.
        messages = [str(client_id)]
        players = game_state["players"]
        # pid = player id
        for pid, player in players.items():
            messages.append(f"player_joined:{pid}")
            if player["ready"]:
                messages.append(f"player_ready:{pid}")

        # handle some events on join to ensure ALL clients are synced

        phase = game_state["phase"]
        if phase != "waiting":
            messages.append("map_options:" + ",".join(game_state["map"]))
        if phase == "voting":
            messages.append("map_voting_started")
        elif phase in ("placement", "playing", "leaderboard"):
            messages.append("map_selected:" + game_state["selected_map"])
            messages.extend(game_state["walls"])
            if phase == "playing":
                elapsed = time.monotonic() - game_state["round_started_at"]
                messages.append(f"finished_placement:{elapsed}")
            elif phase == "leaderboard":
                results = ",".join(
                    f"{pid}={player['finish_time']}" for pid, player in players.items()
                    if player["finish_time"] is not None
                )
                if players and all(player["dead"] for player in players.values()):
                    messages.append("all_players_died")
                else:
                    messages.append("all_players_finished:" + results)
        try:
            conn.sendall(("\n".join(messages) + "\n").encode())
        except OSError:
            conn.close()
            continue
        clients.append(conn)
        # add empty player data to new player
        game_state["players"][client_id] = {
            "ready": False,
            "finished": False,
            "dead": False,
            "finish_time": None,
            "score" : 0,
            "has_placed": False, # has the player placed their object yet
            "voted_map": None
        }

        broadcast(f"player_joined:{client_id}")
        if phase == "voting":
            votes = sum(player["voted_map"] is not None for player in players.values())
            broadcast(f"vote_progress:{votes}:{len(players)}")
    start_new_thread(threaded_client, (conn, client_id))
