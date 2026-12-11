import socket
from _thread import start_new_thread # get thread
from queue import Queue

'''
    messages sent to client:
    
    position:1:250:400
    score:100
    player_joined:2
'''

class Network:
    def __init__(self):
        # creates socket that matches the one used by server
        self.client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

        # sets server address
        # self.server = "127.0.0.1" # to run server and main on same computer
        self.server = "10.12.40.127" # set server as computer IP (for internet hosting)
        self.port = 5555
        self.addr = (self.server, self.port)
        self.messages = Queue()
        self.receive_buffer = ""

        # connect automatically to server
        self.id = self.connect()
        print(self.id)

        start_new_thread(self.listen, ()) # start thread that listens

    def connect(self):
        self.client.connect(self.addr) # connect the client to the server
        return int(self.receive_line())

    def send(self, data): # send all clients the data
        try:
            self.client.sendall((data + "\n").encode())
        except socket.error as e: # print the error if we encounter one
            print(e)

    def close(self): # close the connection
        try:
            self.client.shutdown(socket.SHUT_RDWR)
        except OSError as error:
            print("Could not shut down network socket:", error)
        self.client.close()

    def receive_line(self): # recieve data and turn it into a multiline string to decode
        while "\n" not in self.receive_buffer:
            data = self.client.recv(2048)
            if not data:
                raise ConnectionError("Server closed the connection")
            self.receive_buffer += data.decode()
        line, self.receive_buffer = self.receive_buffer.split("\n", 1)
        return line

    def listen(self): # listen for any data sent
        while True:
            try:
                self.messages.put(self.receive_line())
            except socket.error:
                break

    def get_messages(self): # get messages
        messages = []
        while not self.messages.empty():
            messages.append(self.messages.get()) # get messages and return it
        return messages