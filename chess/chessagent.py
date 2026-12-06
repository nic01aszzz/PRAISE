from abc import ABCMeta, abstractmethod
import uuid
from environments import SimulatedSensor, SimulatedActuator, SimulatedEnvironment
from agents import Agent
import random
import time
from .chessworld import chessEnv
import queue
from statebuffer import StateBuffer
from .chessstrategies import RandomStrategy

#sensor que le brinda al agente el tablero
class BoardSensor(SimulatedSensor):
    #creo q ya esta
    def sense(self):
        response = self._env.get_property(self._agent.id, property_name="tablero")
        return response["tablero"]
    
#sensor que le brinda al agente su color
class ColorSensor(SimulatedSensor):
    def sense(self):
        response = self._env.get_property(self._agent.id, property_name="color")
        return response["color"]
    
#sensor que le brinda al agente información del juego (si termino, en passant, etc)
class GameStateSensor(SimulatedSensor):
    def sense(self):
        response = self._env.get_property(self._agent.id, property_name="game_state")
        return response["game_state"]

class EnPassantSensor(SimulatedSensor):
    def sense(self):
        response = self._env.get_property(self._agent.id, property_name="en_passant")
        return response["en_passant"]

class TurnSensor(SimulatedSensor):
    def sense(self):
        response = self._env.get_property(self._agent.id, property_name="turn_color")
        return response["turn_color"]

class MoveCounterSensor(SimulatedSensor):
    def sense(self):
        response = self._env.get_property(self._agent.id, property_name="move_counter")
        return response["move_counter"]

#la unica accion que va a tener el agente es mover. No va a poder pedir ni aceptar tablas ni rendirse.
class MoverActuator(SimulatedActuator):
    def act(self, origen, destino, promocion=None):
        request_info = {"origen": origen, "destino": destino, "promocion": promocion}
        self._env.take_action(self._agent.id, "move", request_info)

class ChessAgent(Agent):
    def __init__(self, env: SimulatedEnvironment, strategy=None):
        super().__init__()
        self._env = env
        env.add(self.id)

        self.strategy = strategy if strategy else RandomStrategy()
        
        self.buffer = StateBuffer(self.id, env)

        mover = MoverActuator(env)
        mover.agent = self
        self.add_actuator("mover", mover)

        board_sensor = BoardSensor(env)
        board_sensor.agent = self
        self.add_sensor("board_sensor", board_sensor)

        color_sensor = ColorSensor(env)
        color_sensor.agent = self
        self.add_sensor("color_sensor", color_sensor)

        game_state_sensor = GameStateSensor(env)
        game_state_sensor.agent = self
        self.add_sensor("game_state_sensor", game_state_sensor)

        en_passant_sensor = EnPassantSensor(env)
        en_passant_sensor.agent = self
        self.add_sensor("en_passant_sensor", en_passant_sensor)

        turn_sensor = TurnSensor(env)
        turn_sensor.agent = self
        self.add_sensor("turn_sensor", turn_sensor)

        move_counter_sensor = MoveCounterSensor(env)
        move_counter_sensor.agent = self
        self.add_sensor("move_counter_sensor", move_counter_sensor)

    def _perceive(self):
        percept = {}
        for sensor in self._sensors:
            percept[sensor] = self._sensors[sensor].sense()
        return percept

    def function(self, percept):
        action = {}
        my_color = percept["color_sensor"]
        my_board = percept["board_sensor"] 
        target_ep = percept["en_passant_sensor"]
        turn_color = percept["turn_sensor"]

        if my_color != turn_color:
            return action

        move = self.strategy.get_best_move(my_board, my_color, target_ep)

        if move:      
            action["name"] = "move"
            action["params"] = {"origen": move[0], "destino": move[1], "promocion":move[2]}
        return action

    def _act(self, percept):
        action = self.function(percept)
        if not action:
            return
        
        action_actuators = {
            "move": (self._actuators["mover"], ["origen", "destino", "promocion"]),
        }

        actuator, expected_params = action_actuators.get(action["name"], (None, None))
        if actuator:
            args = [action["params"].get(param) for param in expected_params]
            actuator.act(*args)

    def behave(self):
        time.sleep(0.5) 
        percept = self._perceive()
        self._act(percept)

class ChessHuman(Agent):
    def __init__(self, env: SimulatedEnvironment, action_queue=None):
        super().__init__()
        self._env = env
        self.action_queue = action_queue
        env.add(self.id)
        
        self.buffer = StateBuffer(self.id, env)

        mover = MoverActuator(env)
        mover.agent = self
        self.add_actuator("mover", mover)

        color_sensor = ColorSensor(env)
        color_sensor.agent = self
        self.add_sensor("color_sensor", color_sensor)

        turn_sensor = TurnSensor(env)
        turn_sensor.agent = self
        self.add_sensor("turn_sensor", turn_sensor)

        move_counter_sensor = MoveCounterSensor(env)
        move_counter_sensor.agent = self
        self.add_sensor("move_counter_sensor", move_counter_sensor)

    def _perceive(self):
        percept = {}
        for name, sensor in self._sensors.items():
            percept[name] = sensor.sense()
        return percept

    def function(self, percept):
        action = {}
        my_color = percept["color_sensor"]
        turn_color = percept["turn_sensor"]
        move_counter = percept["move_counter_sensor"]

        if my_color != turn_color:
            return action

        if self.action_queue:
            try:
                datos = self.action_queue.get_nowait()
                if datos[0] == "exit":
                    action["name"] = "exit"
                    return action
                origen, destino, promocion = datos
            except queue.Empty:
                return action
        else:
            return action

        action["name"] = "move"
        action["params"] = {
            "origen": origen,
            "destino": destino,
            "promocion": promocion
        }
        return action

    def _act(self, action):
        if not action:
            return True

        if action.get("name") == "exit":
            return False

        action_actuators = {
            "move": (self._actuators["mover"], ["origen", "destino", "promocion"])
        }

        actuator, expected_params = action_actuators.get(action.get("name"), (None, None))
        if actuator:
            args = [action["params"].get(param) for param in expected_params]
            actuator.act(*args)
        return True

    def behave(self):
        percept = self._perceive()
        action = self.function(percept)
        return self._act(action)