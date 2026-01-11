from Conversion import Conversion
from Assembly_ai import Transcription
from Segmentation import Segmentation
from Qui_Parle import SpeakerDetector, trouver_locuteur
from Reconnaissance_faciale import ReconnaissanceFaciale
from LLM_utils import LLM_utils
from datetime import datetime
from RapportReunion import RapportReunion , generer_rapport_reunion
import os 




def Rapport_PDF(resume  , speakers_dict , duration , repertoire , date ,  pdf_repo ):

    # Paramètres
    date_reunion = date
    duree = duration  
    repertoire_images = repertoire 
    
    # Créer le dossier d'exemple s'il n'existe pas
    os.makedirs(repertoire_images, exist_ok=True)
    print(f"\n💡 Placez les photos des participants dans: {repertoire_images}")
    print(f"   Noms suggérés: candidat.jpg, rh.jpg")
    
    # Générer le rapport
    succes = generer_rapport_reunion(
        date=date_reunion,
        duree_minutes=duree,
        repertoire_images=repertoire_images,
        resume=resume,
        speakers_dict=speakers_dict,
        fichier_sortie= pdf_repo
    )
    
    if succes:
        print("\n🎉 Rapport généré ! Ouvrez:" , pdf_repo)
    else:
        print("\n❌ Échec de la génération")





def generer_resume(speakers_dict: dict , PROMPT_RESUME) -> str:

    llm, ok = LLM_utils.initialize()

    if not ok or llm is None:
        raise RuntimeError("Échec de l'initialisation du LLM")

    prompt_final = PROMPT_RESUME.replace(
        "{{SPEAKERS_DICT}}", str(speakers_dict)
    )

    response = llm.invoke(prompt_final)

    if response is None or not hasattr(response, "content"):
        raise RuntimeError("Réponse invalide du LLM")

    return response.content



def Intervalle(speakers_dict: dict):
    speaker_intervalle = dict()
    
    for speaker in speakers_dict.keys():  
        intervals = speakers_dict[speaker]
        
        if len(intervals) == 1:  
            start, end = intervals[0][1], intervals[0][2]
            speaker_intervalle[speaker] = (start, end)
        else:  
            for i in range(len(intervals)):
                start, end = intervals[i][1], intervals[i][2]
                if end - start >= 3:  
                    speaker_intervalle[speaker] = (start, end)
                    break  
    
    return speaker_intervalle

def Retrecir_intervalles(intervalles): 
    for speaker in intervalles.keys():
        start = intervalles[speaker][0]
        end = intervalles[speaker][1]
        if end - start >= 10 :
            end = start + 10 
            intervalles[speaker] = (float(start) , float(end))
            
    return intervalles
    




def Segmenter_Video(Video_path, intervalles):
    Speakers_Segments_path = dict()
    
    for speaker in intervalles.keys():
        try:
            base, ext = os.path.splitext(Video_path)
            Video_output_path = f"{base}_{speaker}{ext}"
            
            # Vérifier si le fichier existe déjà
            if os.path.exists(Video_output_path):
                print(f"⚠️ Le fichier {Video_output_path} existe déjà. Passage au suivant.")
                continue
            
            start, end = intervalles[speaker]
            start = round(start, 2)
            end = round(end, 2)
            
            print("Stockage de segment pour", speaker, "dans", Video_output_path)
            print("Intervalle de segment entre", start, "et", end)
            
            
            Segmentation.segmenter(Video_path, start, end, Video_output_path)
            Speakers_Segments_path[speaker] = Video_output_path
            print("✅ Fait \n")
        except Exception as e:
            print(f"❌ Erreur pour {speaker} :", e)
    
    return Speakers_Segments_path






def main():

    while True:
        date_str = input("Veuillez saisir la date de la réunion (DDMMYYYY) : ")

        try:
            date_reunion = datetime.strptime(date_str, "%d%m%Y")
            date_formatee = date_reunion.strftime("%d-%m-%Y")
            break  # sortie de la boucle si valide

        except ValueError:
            print("❌ Date invalide. Format attendu : DDMMYYYY (ex: 05012026)")

    print("Date de la réunion :", date_formatee)

    DATE = date_formatee
    RERPO_FACES = './known_faces' 


    video = "src/Exemple101.mp4"
    # audio_path = Conversion.MP4_to_MP3(video) 

    PDF_PATH , _ = os.path.splitext(video)
    PDF_PATH = PDF_PATH + '.pdf'


    
    DURATION = round(Segmentation.get_video_duration(video) / 60 , 2)
    print(f"Durée totale : {DURATION:.2f}  Minutes")

    #[Pour Tester]
    audio_path = "https://docs.google.com/uc?export=download&id=1dFeCnG1Z82NtAi8l4C9yg0Rpv2G-aZnF"
    print("Audio_File:", audio_path)
    
    speakers_dict = Transcription.Transcrire(audio_path)  
    print("Speakers_dict:", speakers_dict)
    
    intervalles = Intervalle(speakers_dict)
    print("Intervalles:", intervalles)
    
    intervalles =Retrecir_intervalles(intervalles)
    print('Intervale Retrecis ====== ' , intervalles)
    


    
    Segments_dict = Segmenter_Video(video , intervalles)
    print(Segments_dict)

    for spkr in Segments_dict.keys():

        video_path = Segments_dict[spkr]
        print(f"📹 Traitement de la vidéo : {video_path}")
        
        
        base, ext = os.path.splitext(video_path)
        
        
        video_name = os.path.basename(base)  
        
        
        output_dir = 'unknown_faces'
        os.makedirs(output_dir, exist_ok=True)
        
        
        image_path = os.path.join(output_dir, f'{spkr}.jpg')  
        print(f"💾 Image de sortie : {image_path}")
    
    
        detector = SpeakerDetector(debug=True, max_faces=5)
        photo_path = detector.detect_speaker(video_path, image_path)
        
        if photo_path:
            print(f"✅ Photo sauvegardée : {photo_path}\n")
        else:
            print(f"❌ Échec pour {spkr}\n")
    
    reconnaissance = ReconnaissanceFaciale()
    resultats = reconnaissance.identifier_locuteurs("known_faces", "unknown_faces")
    print(resultats)

    Mapped = resultats
    Mapped_sans_ext = {}

    for key, value in Mapped.items():
        base, _ = os.path.splitext(key)
        Mapped_sans_ext[base] = value

    print(Mapped_sans_ext)

    new_speakers_dict = {}

    for k, v in speakers_dict.items():
        new_key = Mapped_sans_ext.get(k, k)
        new_speakers_dict[new_key] = v

    speakers_dict = new_speakers_dict  



    with open("src/Prompt_Resume.txt", "r", encoding="utf-8") as f:
        PROMPT_RESUME = f.read() 

    resume = generer_resume(speakers_dict , PROMPT_RESUME)  




    Rapport_PDF(resume , speakers_dict , duration=DURATION , repertoire=RERPO_FACES , date=DATE , pdf_repo=PDF_PATH)  



if __name__ == "__main__":
    main()
