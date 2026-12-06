from .chessworld import chessEnv, white_color, black_color
from .chessagent import ChessAgent, ChessHuman
from statebuffer import StateBuffer 
from .chessrenderers import ConsoleRenderer, PygameRenderer 
from .chessstrategies import RandomStrategy, GreedyStrategy
import uuid
import random
import time
import threading
import queue

def agent_thread_worker(jugador, env):
    while True:
        status = env.get_game_status()
        if status != "in_progress":
            break
        
        resultado = jugador.behave()
        if resultado is False: 
            break
        time.sleep(0.05)

def renderer_thread_worker(renderer, env):
    while True:
        status = env.get_game_status()
        if status != "in_progress":
            renderer.render()
            break
            
        renderer.render()
        time.sleep(0.1)

agent_finished_flag = False
event_render_ready = threading.Event()

def mainConsoleRenderer(env, modo):
    jugadores = []
    renderers = []
    print_lock = threading.Lock()

    if modo == "1":
        q_blanco = queue.Queue()
        q_negro = queue.Queue()
        
        blanco = ChessHuman(env, q_blanco)
        negro = ChessHuman(env, q_negro)
        env._agents_colors[blanco.id] = white_color
        env._agents_colors[negro.id] = black_color
        
        ren_blanco = ConsoleRenderer(print_lock, white_color, q_blanco)
        ren_blanco.observe(blanco.buffer)
        ren_negro = ConsoleRenderer(print_lock, black_color, q_negro)
        ren_negro.observe(negro.buffer)
        
        jugadores.extend([blanco, negro])
        renderers.extend([ren_blanco, ren_negro])

    elif modo == "2":
        q_humano = queue.Queue()
        
        eleccion = random.randint(1, 2)
        color_humano = white_color if eleccion == 1 else black_color
        color_agente = black_color if eleccion == 1 else white_color
        
        humano = ChessHuman(env, q_humano)
        agente = ChessAgent(env)
        
        env._agents_colors[humano.id] = color_humano
        env._agents_colors[agente.id] = color_agente
        
        ren_humano = ConsoleRenderer(print_lock, color_humano, q_humano)
        ren_humano.observe(humano.buffer)
        
        jugadores.extend([humano, agente])
        renderers.append(ren_humano)

    elif modo == "3":
        agente_blanco = ChessAgent(env, strategy=GreedyStrategy())
        agente_negro = ChessAgent(env, strategy=RandomStrategy())
        env._agents_colors[agente_blanco.id] = white_color
        env._agents_colors[agente_negro.id] = black_color
        
        espectador_id = uuid.uuid1().int
        env.add(espectador_id)
        buffer_espectador = StateBuffer(espectador_id, env)
        
        ren_espectador = ConsoleRenderer(print_lock)
        ren_espectador.observe(buffer_espectador)
        
        jugadores.extend([agente_blanco, agente_negro])
        renderers.append(ren_espectador)

    env._update_statebuffers()
    
    hilos_ren = []
    
    for ren in renderers:
        t_ren = threading.Thread(target=renderer_thread_worker, args=(ren, env), daemon=True)
        hilos_ren.append(t_ren)
        t_ren.start()
        
    for jug in jugadores:
        t_jug = threading.Thread(target=agent_thread_worker, args=(jug, env), daemon=True)
        t_jug.start()

    while True:
        status = env.get_game_status()
        if status != "in_progress":
            for t_ren in hilos_ren:
                t_ren.join()
            env._update_statebuffers()
            for ren in renderers:
                ren.render()
            break
        
        time.sleep(1)

    print("Historial de Movimientos:")
    mov_counter = 1
    for mov in env.get_move_history():
        print(mov_counter, mov)
        mov_counter += 1

def mainPygameRenderer(env, modo):
    global agent_finished_flag
    agent_finished_flag = False
    
    action_queue = queue.Queue()
    jugadores = {}

    if modo == "1":
        # Humano vs Humano
        blanco = ChessHuman(env, action_queue)
        negro = ChessHuman(env, action_queue)
        env._agents_colors[blanco.id] = white_color
        env._agents_colors[negro.id] = black_color
        
        jugadores[white_color] = blanco
        jugadores[black_color] = negro

    elif modo == "2":
        # Humano vs IA
        humano = ChessHuman(env, action_queue)
        agente = ChessAgent(env)
        
        eleccion = random.randint(1, 2)
        color_humano = white_color if eleccion == 1 else black_color
        color_agente = black_color if eleccion == 1 else white_color
        
        env._agents_colors[humano.id] = color_humano
        env._agents_colors[agente.id] = color_agente
        
        jugadores[color_humano] = humano
        jugadores[color_agente] = agente

    elif modo == "3":
        # IA vs IA
        agente_blanco = ChessAgent(env)
        agente_negro = ChessAgent(env)
        env._agents_colors[agente_blanco.id] = white_color
        env._agents_colors[agente_negro.id] = black_color
        
        jugadores[white_color] = agente_blanco
        jugadores[black_color] = agente_negro

    arbitro_id = uuid.uuid1().int
    env.add(arbitro_id)
    buffer = StateBuffer(arbitro_id, env)
    
    renderer = PygameRenderer(action_queue=action_queue) 
    renderer.observe(statebuffer=buffer) 
    env._update_statebuffers()

    thread_logic = threading.Thread(
        target=game_logic_thread_pygame, 
        args=(env, jugadores)
    )
    thread_logic.start()

    while not agent_finished_flag:
        renderer.render()
        event_render_ready.set()
        time.sleep(0.03)

    thread_logic.join()

def game_logic_thread_pygame(env, jugadores):
    global agent_finished_flag

    lista_jugadores = list(jugadores.values())

    while True:
        status = env.get_game_status()
        if status != "in_progress":
            break

        for jugador in lista_jugadores:
            resultado = jugador.behave()
            if resultado is False:
                agent_finished_flag = True
                return

        event_render_ready.wait(timeout=0.03) 
        event_render_ready.clear()
        
    agent_finished_flag = True

def main():    
    env = chessEnv()
    print("1. Humano vs Humano")
    print("2. Humano vs IA")
    print("3. IA vs IA")
    modo = input("Seleccione modo (1/2/3): ").strip()
    

    tipo_tablero = input("¿Desea comenzar una partida nueva (1) o cargar un tablero desde FEN (2)? ").strip()
    if tipo_tablero == "2":
        fen_str = input("Ingresa la cadena FEN: ").strip()
        try:
            env.FEN_board_loader(fen_str)
            print("Tablero FEN cargado exitosamente.")
        except Exception as e:
            print(f"Error al cargar FEN: {e}")
            print("Se jugará con el tablero estándar.")


    mainConsoleRenderer(env, modo) 
 
if __name__ == "__main__":
    main()

