import random
import copy
from .chessworld import chessEnv, Queen, Rook, Bishop, Knight

class MoveStrategy:
    def generate_valid_moves(self, board, color, en_passant_target):
        valid_moves = []
        for pos_origen, pieza in board.items():
            if pieza is not None and pieza.color == color:
                if type(pieza).__name__ == "Pawn":
                    possible_moves = pieza.legal_moves(pos_origen, board, en_passant_target)
                else:
                    possible_moves = pieza.legal_moves(pos_origen, board)
                
                for pos_destino in possible_moves:
                    if chessEnv.safe_movement(pos_origen, pos_destino, color, board):
                        promocion = None
                        if type(pieza).__name__ == "Pawn":
                            if (color == "white" and pos_destino[1] == '8') or (color == "black" and pos_destino[1] == '1'):
                                promocion = 'q' 
                                
                        valid_moves.append((pos_origen, pos_destino, promocion))
        return valid_moves

    def get_best_move(self, board, color, en_passant_target):
        return None

class RandomStrategy(MoveStrategy):
    def get_best_move(self, board, color, en_passant_target):
        valid_moves = self.generate_valid_moves(board, color, en_passant_target)
        if valid_moves:
            return random.choice(valid_moves)
        return None

class GreedyStrategy(MoveStrategy):
    def get_best_move(self, board, color, en_passant_target):
        valid_moves = self.generate_valid_moves(board, color, en_passant_target)
        if not valid_moves:
            return None

        best_move = None
        max_score = float('-inf')

        for move in valid_moves:
            origen, destino, promocion = move
            
            # simulamos el mov
            sim_board = copy.deepcopy(board)
            pieza = sim_board[origen]
            sim_board[destino] = pieza
            sim_board[origen] = None
            
            # simulamos coronacion, por ahora simplificado siempre a reina
            if promocion:
                clases_promocion = {'q': Queen, 'r': Rook, 'b': Bishop, 'n': Knight}
                sim_board[destino] = clases_promocion.get(promocion, Queen)(color)

            score = self.evaluate_board(sim_board, color)
            
            if score > max_score or (score == max_score and random.random() > 0.5):
                max_score = score
                best_move = move

        return best_move

    def evaluate_board(self, board, my_color):
        valores = {'Pawn': 1, 'Knight': 3, 'Bishop': 3, 'Rook': 5, 'Queen': 9, 'King': 100}
        score = 0
        enemy_color = "black" if my_color == "white" else "white"
        
        for pos, pieza in board.items():
            if pieza is not None:
                valor = valores.get(type(pieza).__name__, 0)
                if pieza.color == my_color:
                    score += valor
                else:
                    score -= valor
                    
        #seguridad de los reyes
        if chessEnv.check_check(my_color, board):
            score -= 50
        if chessEnv.check_check(enemy_color, board):
            score += 50
            
        return score