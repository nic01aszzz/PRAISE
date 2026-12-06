import sys
import time
import pygame
from renderers import IRenderer
import os

class ConsoleRenderer(IRenderer):
    def __init__(self, print_lock, color_asignado=None, action_queue=None):
        self.environment_statebuffer = None
        self.color_asignado = color_asignado
        self.action_queue = action_queue
        self.last_rendered_move = -1
        self.print_lock = print_lock

    def observe(self, statebuffer):
        self.environment_statebuffer = statebuffer
    
    def render(self):
        if self.environment_statebuffer is None:
            return
            
        state = self.environment_statebuffer.get_state()
        if not state:
            return
            
        move_counter = state.get("game_info", {}).get("move_counter", 0)
        status = state.get("status")
        turn_color = state.get("turn_color")
        
        is_my_turn = (self.action_queue and self.color_asignado and status == "in_progress" and turn_color == self.color_asignado)
        needs_print = (move_counter != self.last_rendered_move)

        if not is_my_turn and not needs_print:
            return

        with self.print_lock:
            if needs_print:
                board = state.get("tablero", {})
                if self.color_asignado == "black":
                    filas = ['1', '2', '3', '4', '5', '6', '7', '8']
                    columnas = ['h', 'g', 'f', 'e', 'd', 'c', 'b', 'a']
                else:
                    filas = ['8', '7', '6', '5', '4', '3', '2', '1']
                    columnas = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h']

                titulo = f"Vista de {self.color_asignado.upper()}" if self.color_asignado else "Vista de ESPECTADOR"
                print(f"\n--- {titulo} ---")
                
                for fila in filas:
                    fila_visual = f"{fila} |" 
                    for col in columnas:
                        clave = col + fila
                        pieza = board.get(clave)

                        if pieza is None:
                            fila_visual += ". "
                        else:
                            nombre = type(pieza).__name__[1] if type(pieza).__name__ == "Knight" else type(pieza).__name__[0] 
                            nombre = nombre.lower() if pieza.color == "black" else nombre.upper()
                            fila_visual += nombre + " "
                    print(fila_visual + f"| {fila}")
                    
                print("  -----------------")
                if self.color_asignado == "black":
                    print("   h g f e d c b a\n")
                else:
                    print("   a b c d e f g h\n")
                self.last_rendered_move = move_counter

            if is_my_turn:
                while True:
                    origen = input(f"[{self.color_asignado}] Origen (ej: e2) o 'exit': ").strip()
                    if origen == "exit":
                        self.action_queue.put(("exit", None))
                        return
                    
                    pieza = state.get("tablero", {}).get(origen)
                    if pieza is None:
                        print("Casilla vacía, intente de nuevo.")
                        continue
                    if pieza.color != self.color_asignado:
                        print(f"Error: No puedes mover piezas del oponente. Eres {self.color_asignado}.")
                        continue
                        
                    destino = input(f"[{self.color_asignado}] Destino (ej: e4): ").strip()

                    promocion = None

                    if type(pieza).__name__ == "Pawn":
                        if (self.color_asignado == "white" and destino[1] == '8') or (self.color_asignado == "black" and destino[1] == '1'):
                            promocion = input("Coronar a (q/r/b/n): ").strip().lower()
                            if promocion not in ['q', 'r', 'b', 'n']:
                                promocion = 'q'

                    self.action_queue.put((origen, destino, promocion))
                    return

class PygameRenderer(IRenderer):
    def __init__(self, action_queue=None, window_size=640):
        pygame.init()
        self.width = window_size
        self.height = window_size
        self.sq_size = self.width // 8
        self.screen = pygame.display.set_mode((self.width, self.height))
        pygame.display.set_caption("ChessWorld - Pygame Renderer")
        
        self.statebuffer = None
        self.action_queue = action_queue
        
        #colores
        self.light_color = (240, 217, 181)
        self.dark_color = (181, 136, 99)
        self.highlight_color = (255, 0, 0) 

        #conversion directa de coordenadas
        self.cols = 'abcdefgh'
        self.rows = '87654321' 
        
        self.origen_seleccionado = None

        self.piece_images = {}
        self.cargar_imagenes()

    def cargar_imagenes(self):
        piezas = ['Pawn', 'Knight', 'Bishop', 'Rook', 'Queen', 'King']
        colores = ['white', 'black']
        carpeta_actual = os.path.dirname(os.path.abspath(__file__))
        ruta_carpeta = os.path.join(carpeta_actual, "assets")
        
        for color in colores:
            for pieza in piezas:
                nombre_archivo = f"{color}_{pieza}.png"
                ruta_completa = os.path.join(ruta_carpeta, nombre_archivo)
                
                try:
                    imagen = pygame.image.load(ruta_completa)
                    imagen_escalada = pygame.transform.smoothscale(imagen, (self.sq_size, self.sq_size))
                    self.piece_images[(pieza, color)] = imagen_escalada
                except FileNotFoundError:
                    print(f"Advertencia: No se encontró la imagen {ruta_completa}")
                    self.piece_images[(pieza, color)] = None

    def observe(self, statebuffer):
        self.statebuffer = statebuffer

    def render(self):
        if self.statebuffer is None:
            return

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                if self.action_queue:
                    self.action_queue.put(("exit", "exit"))
                pygame.quit()
                sys.exit()
                
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1 and self.action_queue: 
                    x, y = pygame.mouse.get_pos()
                    col_idx = x // self.sq_size
                    row_idx = y // self.sq_size
                    
                    if 0 <= col_idx <= 7 and 0 <= row_idx <= 7:
                        casilla_clickeada = self.cols[col_idx] + self.rows[row_idx]
                        
                        if self.origen_seleccionado is None:
                            self.origen_seleccionado = casilla_clickeada
                        else:
                            destino = casilla_clickeada
                            if self.origen_seleccionado == destino:
                                self.origen_seleccionado = None
                            else:
                                self.action_queue.put((self.origen_seleccionado, destino))
                                self.origen_seleccionado = None

        state = self.statebuffer.get_state()
        if not state:
            return

        tablero = state.get("tablero", {})

        for r in range(8):
            for c in range(8):
                color = self.light_color if (r + c) % 2 == 0 else self.dark_color
                rect = pygame.Rect(c * self.sq_size, r * self.sq_size, self.sq_size, self.sq_size)
                pygame.draw.rect(self.screen, color, rect)

        if self.origen_seleccionado:
            c = self.cols.index(self.origen_seleccionado[0])
            r = self.rows.index(self.origen_seleccionado[1])
            rect_sel = pygame.Rect(c * self.sq_size, r * self.sq_size, self.sq_size, self.sq_size)
            pygame.draw.rect(self.screen, self.highlight_color, rect_sel)

        for pos, piece in tablero.items():
            if piece is not None:
                c = self.cols.index(pos[0])
                r = self.rows.index(pos[1])
                
                piece_type = type(piece).__name__
                piece_color = piece.color
                imagen = self.piece_images.get((piece_type, piece_color))
                
                if imagen:
                    self.screen.blit(imagen, (c * self.sq_size, r * self.sq_size))

        if self.origen_seleccionado:
            c = self.cols.index(self.origen_seleccionado[0])
            r = self.rows.index(self.origen_seleccionado[1])
            rect_borde = pygame.Rect(c * self.sq_size, r * self.sq_size, self.sq_size, self.sq_size)
            pygame.draw.rect(self.screen, (255, 0, 0), rect_borde, width=4)

        pygame.display.flip()