import cv2
import mediapipe as mp
from math import hypot
from collections import defaultdict
import numpy as np
from typing import Tuple, Optional, Dict


class SpeakerDetector:
    
    TOP_LIP_POINTS = [13, 82, 312]  # Centre, gauche, droite
    
    BOTTOM_LIP_POINTS = [14, 87, 317]  # Centre, gauche, droite
    # Coins de la bouche
    MOUTH_LEFT = 61
    MOUTH_RIGHT = 291
    
    # Paramètres de détection optimisés
    SPEECH_THRESHOLD = 0.025  
    MIN_SPEECH_FRAMES = 3 
    FACE_MATCH_THRESHOLD = 0.15  
    MARGIN = 20  
    FRAME_SKIP = 3  

    def __init__(self, debug: bool = False, max_faces: int = 3):
       
        self.mp_face_mesh = mp.solutions.face_mesh
        self.face_mesh = self.mp_face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=max_faces,  
            refine_landmarks=False, 
            min_detection_confidence=0.6,  
            min_tracking_confidence=0.6  
        )
        self.debug = debug
    
    @staticmethod
    def _get_face_descriptor(landmarks, frame_width: int, frame_height: int) -> Tuple[float, float, float]:
        
        nose_tip = landmarks[1]  
        mouth_center = landmarks[13] 
        
        center_x = nose_tip.x * frame_width
        center_y = nose_tip.y * frame_height
        
        
        face_size = abs(mouth_center.y - nose_tip.y) * frame_height
        
        return (center_x, center_y, face_size)
    
    @staticmethod
    def _distance_between_faces(face1: Tuple[float, float, float], 
                               face2: Tuple[float, float, float]) -> float:
        
        dx = face1[0] - face2[0]
        dy = face1[1] - face2[1]
        dw = abs(face1[2] - face2[2]) / max(face1[2], face2[2], 1)
        return np.sqrt(dx*dx + dy*dy) / 1000 + dw
    
    def _match_face_id(self, face_id: Tuple[float, float, float], 
                       existing_ids: Dict) -> Optional[Tuple[float, float, float]]:
        
        for existing_id in existing_ids.keys():
            if self._distance_between_faces(face_id, existing_id) < self.FACE_MATCH_THRESHOLD:
                return existing_id
        return None
    
    def _calculate_lip_distance(self, landmarks, frame_width: int, frame_height: int) -> Tuple[float, float]:
        
        # Distance verticale simplifiée - seulement 3 points au lieu de 10+
        vertical_distances = []
        for i in range(len(self.TOP_LIP_POINTS)):
            top_pt = landmarks[self.TOP_LIP_POINTS[i]]
            bottom_pt = landmarks[self.BOTTOM_LIP_POINTS[i]]
            dist = abs(bottom_pt.y - top_pt.y)
            vertical_distances.append(dist)
        
        avg_vertical = np.mean(vertical_distances)
        
        # Distance horizontale (ouverture de la bouche)
        left_corner = landmarks[self.MOUTH_LEFT]
        right_corner = landmarks[self.MOUTH_RIGHT]
        horizontal = abs(right_corner.x - left_corner.x)
        
        return avg_vertical, horizontal
    
    def _calculate_mouth_aspect_ratio(self, landmarks) -> float:
       
       
        top_center = landmarks[13]
        bottom_center = landmarks[14]
        A = abs(bottom_center.y - top_center.y)
        
        
        left_corner = landmarks[61]
        right_corner = landmarks[291]
        D = abs(right_corner.x - left_corner.x)
        
       
        if D < 0.001:
            return 0
        return A / D
    
    def _extract_face_image(self, frame: np.ndarray, 
                           landmarks, 
                           frame_width: int, 
                           frame_height: int) -> Optional[np.ndarray]:
        
        key_points = [1, 33, 263, 152, 10]  
        
        x_coords = [landmarks[i].x * frame_width for i in key_points]
        y_coords = [landmarks[i].y * frame_height for i in key_points]
        
        x_min = int(min(x_coords))
        x_max = int(max(x_coords))
        y_min = int(min(y_coords))
        y_max = int(max(y_coords))
        
       
        y_start = max(0, y_min - self.MARGIN)
        y_end = min(frame_height, y_max + self.MARGIN)
        x_start = max(0, x_min - self.MARGIN)
        x_end = min(frame_width, x_max + self.MARGIN)
        
        face_img = frame[y_start:y_end, x_start:x_end]
        
        return face_img if face_img.size > 0 else None
    
    def detect_speaker(self, video_path: str, output_photo: str) -> Optional[str]:
        
        # Ouvrir la vidéo
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            print(f"❌ ERREUR: Impossible d'ouvrir la vidéo: {video_path}")
            return None
        
        # Récupérer les informations de la vidéo
        fps = int(cap.get(cv2.CAP_PROP_FPS))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        frame_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        frame_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        print(f"\n🎥 Analyse de la vidéo: {video_path}")
        print(f"   FPS: {fps}, Frames totales: {total_frames}")
        print(f"   Résolution: {frame_width}x{frame_height}")
        print(f"   Seuil de parole: {self.SPEECH_THRESHOLD}")
        
        # Structures de données pour le suivi
        speaker_scores = defaultdict(float)
        speaker_frame_count = defaultdict(int)
        best_face_images = {}
        best_face_scores = {}
        
        frame_count = 0
        processed_frames = 0
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            frame_count += 1
            
            
            if frame_count % self.FRAME_SKIP != 0:
                continue
            
            processed_frames += 1
            
            
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            
            results = self.face_mesh.process(rgb_frame)
            
            if results.multi_face_landmarks:
                for face_landmarks in results.multi_face_landmarks:
                    landmarks = face_landmarks.landmark
                    
                    
                    vertical_dist, horizontal_dist = self._calculate_lip_distance(
                        landmarks, frame_width, frame_height
                    )
                    mar = self._calculate_mouth_aspect_ratio(landmarks)
                    
                    
                    speech_score = vertical_dist + (mar * 0.5)
                    
                    
                    face_id = self._get_face_descriptor(landmarks, frame_width, frame_height)
                    matched_id = self._match_face_id(face_id, speaker_scores)
                    
                    if matched_id:
                        face_id = matched_id
                    
                    
                    if speech_score > self.SPEECH_THRESHOLD:
                        speaker_scores[face_id] += speech_score
                        speaker_frame_count[face_id] += 1
                        
                        
                        if face_id not in best_face_scores or speech_score > best_face_scores[face_id]:
                            face_img = self._extract_face_image(
                                frame, landmarks, frame_width, frame_height
                            )
                            if face_img is not None:
                                best_face_images[face_id] = face_img
                                best_face_scores[face_id] = speech_score
                    
                    if self.debug and speech_score > self.SPEECH_THRESHOLD:
                        print(f"   Frame {frame_count}: Score={speech_score:.4f}, "
                              f"Vertical={vertical_dist:.4f}, MAR={mar:.4f}")
            
           
            if processed_frames % 50 == 0:
                progress = (frame_count / total_frames) * 100
                print(f"   Progression: {progress:.1f}% ({frame_count}/{total_frames})")
        
        cap.release()
        
        
        if not speaker_scores:
            print("\n❌ Aucun locuteur détecté dans la vidéo.")
            return None
        
        
        valid_speakers = {k: v for k, v in speaker_scores.items() 
                         if speaker_frame_count[k] >= self.MIN_SPEECH_FRAMES}
        
        if not valid_speakers:
            print(f"\n❌ Aucun locuteur n'a parlé pendant au moins {self.MIN_SPEECH_FRAMES} frames.")
            return None
        
        
        main_speaker_id = max(valid_speakers, key=valid_speakers.get)
        main_score = valid_speakers[main_speaker_id]
        main_frames = speaker_frame_count[main_speaker_id]
        
        # Afficher les résultats
        print(f"\n✅ --- Analyse Terminée ---")
        print(f"   Nombre de locuteurs détectés: {len(valid_speakers)}")
        print(f"   Locuteur principal:")
        print(f"      - Frames de parole: {main_frames}")
        print(f"      - Score total: {main_score:.4f}")
        print(f"      - Pourcentage du temps: {(main_frames/processed_frames)*100:.1f}%")
        
        
        if len(valid_speakers) > 1:
            print(f"\n   Autres locuteurs:")
            for speaker_id, score in sorted(valid_speakers.items(), 
                                           key=lambda x: x[1], reverse=True)[1:]:
                frames = speaker_frame_count[speaker_id]
                print(f"      - Frames: {frames}, Score: {score:.4f}, "
                      f"Temps: {(frames/processed_frames)*100:.1f}%")
        
        
        if main_speaker_id in best_face_images:
            final_image = best_face_images[main_speaker_id]
            
            # Améliorer la qualité de l'image
            final_image = cv2.detailEnhance(final_image, sigma_s=10, sigma_r=0.15)
            
            cv2.imwrite(output_photo, final_image)
            print(f"\n📸 Photo du locuteur principal sauvegardée: {output_photo}")
            return output_photo
        else:
            print("\n❌ Erreur: Aucune image disponible pour le locuteur principal.")
            return None
    
    def __del__(self):
        """Ferme proprement MediaPipe."""
        if hasattr(self, 'face_mesh'):
            self.face_mesh.close()


# Fonction utilitaire pour utilisation simple
def trouver_locuteur(video_path: str, 
                     output_photo: str = "locuteur_principal.jpg",
                     debug: bool = False,
                     max_faces: int = 3) -> Optional[str]:

    try:
        detector = SpeakerDetector(debug=debug, max_faces=max_faces)
        return detector.detect_speaker(video_path, output_photo)
    except Exception as e:
        print(f"❌ Erreur: {e}")
        import traceback
        traceback.print_exc()
        return None


