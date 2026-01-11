import cv2
import numpy as np
import os
from typing import List, Dict, Optional, Tuple
from pathlib import Path


class ReconnaissanceFaciale:
    
    def __init__(self, model_name: str = "Facenet512", distance_metric: str = "cosine", tolerance: float = 0.4):
        """
        Initialise le système de reconnaissance faciale
        
        Args:
            model_name: Modèle à utiliser ('Facenet512', 'Facenet', 'ArcFace', etc.)
            distance_metric: 'cosine', 'euclidean', ou 'euclidean_l2'
            tolerance: Seuil de distance (plus bas = plus strict)
        """
        try:
            from deepface import DeepFace
            self.DeepFace = DeepFace
            self.model_name = model_name
            self.distance_metric = distance_metric
            self.tolerance = tolerance
            self.SUPPORTED_FORMATS = ('.png', '.jpg', '.jpeg', '.bmp', '.webp')
            
            print(f"⏳ Chargement du modèle {model_name}...")
            self._precharger_modele()
            print(f"✓ Modèle {model_name} chargé\n")
            
        except ImportError:
            raise ImportError(
                "Le module 'deepface' n'est pas installé.\n"
                "Installation: pip install deepface"
            )

    def _precharger_modele(self):
        try:
            test_img = np.random.randint(0, 255, (224, 224, 3), dtype=np.uint8)
            self.DeepFace.represent(test_img, model_name=self.model_name, enforce_detection=False)
        except:
            pass

    def _charger_image(self, chemin: str) -> Optional[np.ndarray]:
        if not os.path.exists(chemin):
            return None
            
        img = cv2.imread(chemin)
        if img is None or img.size == 0:
            return None
        
        return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

    def _extraire_embeddings(self, image: np.ndarray, align: bool = True) -> List[np.ndarray]:
        if image is None or image.size == 0:
            return []
        
        try:
            results = self.DeepFace.represent(
                img_path=image,
                model_name=self.model_name,
                enforce_detection=True,
                align=align,
                detector_backend='opencv'
            )
            
            embeddings = [np.array(result['embedding']) for result in results]
            return embeddings
            
        except:
            return []

    def _calculer_distance(self, embedding1: np.ndarray, embedding2: np.ndarray) -> float:
        if self.distance_metric == "cosine":
            return float(1 - np.dot(embedding1, embedding2) / 
                        (np.linalg.norm(embedding1) * np.linalg.norm(embedding2)))
        elif self.distance_metric == "euclidean":
            return float(np.linalg.norm(embedding1 - embedding2))
        elif self.distance_metric == "euclidean_l2":
            return float(np.linalg.norm(
                embedding1 / np.linalg.norm(embedding1) - 
                embedding2 / np.linalg.norm(embedding2)
            ))
        else:
            raise ValueError(f"Métrique inconnue: {self.distance_metric}")

    def charger_visages_connus(self, known_faces_dir: str) -> Tuple[List[np.ndarray], List[str]]:
        known_embeddings = []
        known_names = []
        
        chemin = Path(known_faces_dir)
        if not chemin.is_dir():
            return [], []

        print(f"📂 Chargement des visages connus depuis '{known_faces_dir}'...")
        
        for fichier in sorted(chemin.iterdir()):
            if not fichier.suffix.lower() in self.SUPPORTED_FORMATS:
                continue
                
            nom = fichier.stem
            img = self._charger_image(str(fichier))
            
            if img is None:
                continue
                
            try:
                embeddings = self._extraire_embeddings(img, align=True)
                
                if embeddings:
                    known_embeddings.append(embeddings[0])
                    known_names.append(nom)
                    print(f"  ✓ {nom} chargé")
                    
            except Exception as e:
                print(f"  ✗ Erreur: {fichier.name}")

        print(f"✓ {len(known_embeddings)} visage(s) connu(s) chargé(s)\n")
        return known_embeddings, known_names

    def identifier_visage(self, embedding: np.ndarray, 
                         known_embeddings: List[np.ndarray], 
                         known_names: List[str]) -> str:
        """Identifie un visage et retourne uniquement le nom"""
        if not known_embeddings:
            return "Inconnu"
        
        distances = [self._calculer_distance(embedding, known_emb) for known_emb in known_embeddings]
        min_idx = np.argmin(distances)
        min_distance = distances[min_idx]
        
        if min_distance < self.tolerance:
            return known_names[min_idx]
        
        return "Inconnu"

    def identifier_locuteurs(self, known_faces_dir: str, 
                            unknown_faces_dir: str) -> Dict[str, str]:
        """
        Identifie les visages et retourne un dictionnaire simple
        
        Args:
            known_faces_dir: Répertoire contenant les visages connus
            unknown_faces_dir: Répertoire contenant les images à identifier
            
        Returns:
            Dict[str, str]: {nom_image: nom_détecté}
        """
        known_embeddings, known_names = self.charger_visages_connus(known_faces_dir)
        
        if not known_embeddings:
            print("❌ Aucun visage connu chargé.")
            return {}

        results: Dict[str, str] = {}
        chemin = Path(unknown_faces_dir)
        
        if not chemin.is_dir():
            print(f"⚠️  Répertoire introuvable : {unknown_faces_dir}")
            return {}

        print(f"📂 Identification des visages dans '{unknown_faces_dir}'...")
        
        for fichier in sorted(chemin.iterdir()):
            if not fichier.suffix.lower() in self.SUPPORTED_FORMATS:
                continue
                
            img = self._charger_image(str(fichier))
            if img is None:
                results[fichier.name] = "Erreur"
                continue
                
            try:
                embeddings = self._extraire_embeddings(img, align=True)
                
                if not embeddings:
                    results[fichier.name] = "Aucun visage"
                    print(f"  ✗ {fichier.name}: Aucun visage détecté")
                    continue
                
                # Prendre le premier visage détecté
                nom = self.identifier_visage(embeddings[0], known_embeddings, known_names)
                results[fichier.name] = nom
                
                print(f"  ✓ {fichier.name}: {nom}")
                
            except Exception as e:
                results[fichier.name] = "Erreur"
                print(f"  ✗ {fichier.name}: Erreur")

        return results


def main():
    """Fonction principale d'exécution"""
    KNOWN_DIR = "known_faces"
    UNKNOWN_DIR = "unknown_faces"
    
    print("\n🚀 Système de reconnaissance faciale\n")
    
    try:
        reconnaissance = ReconnaissanceFaciale(
            model_name="Facenet512",
            distance_metric="cosine",
            tolerance=0.4
        )
        
        # Identification - retourne dict simple
        resultats = reconnaissance.identifier_locuteurs(KNOWN_DIR, UNKNOWN_DIR)
        
        # Affichage simple
        print("\n" + "="*50)
        print("📊 RÉSULTATS")
        print("="*50)
        for image, nom in resultats.items():
            print(f"{image} → {nom}")
        print("="*50)
        
        return resultats
        
    except ImportError as e:
        print(f"\n❌ Erreur: {e}")
    except Exception as e:
        print(f"\n❌ Erreur: {e}")


if __name__ == '__main__':
    main()