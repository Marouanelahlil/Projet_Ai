import streamlit as st
import os
from datetime import datetime
import tempfile
import json
from pathlib import Path

# Importer les fonctions du pipeline
from Conversion import Conversion
from Assembly_ai import Transcription
from Segmentation import Segmentation
from Qui_Parle import SpeakerDetector, trouver_locuteur
from Reconnaissance_faciale import ReconnaissanceFaciale
from LLM_utils import LLM_utils
from RapportReunion import RapportReunion, generer_rapport_reunion

# Configuration de la page
st.set_page_config(
    page_title="Générateur de Rapport de Réunion",
    page_icon="📝",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS personnalisé
st.markdown("""
    <style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        text-align: center;
        padding: 1rem 0;
    }
    .subtitle {
        text-align: center;
        color: #666;
        font-size: 1.1rem;
        margin-bottom: 2rem;
    }
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem;
        border-radius: 10px;
        color: white;
        text-align: center;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
    }
    .stButton>button {
        width: 100%;
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        color: white;
        border: none;
        padding: 0.75rem 1.5rem;
        border-radius: 8px;
        font-weight: 600;
        transition: all 0.3s;
    }
    .stButton>button:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 12px rgba(0,0,0,0.15);
    }
    .status-box {
        padding: 1rem;
        border-radius: 8px;
        margin: 0.5rem 0;
        border-left: 4px solid #667eea;
        background: #f8f9fa;
    }
    </style>
""", unsafe_allow_html=True)

# Initialiser les variables de session
if 'history' not in st.session_state:
    st.session_state.history = []
if 'current_analysis' not in st.session_state:
    st.session_state.current_analysis = None

# ========== FONCTIONS DU PIPELINE ==========

def Intervalle(speakers_dict: dict):
    """Extrait les intervalles de temps pour chaque locuteur"""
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
    """Réduit les intervalles trop longs à 10 secondes maximum"""
    for speaker in intervalles.keys():
        start = intervalles[speaker][0]
        end = intervalles[speaker][1]
        if end - start >= 10:
            end = start + 10 
            intervalles[speaker] = (float(start), float(end))
    return intervalles

def Segmenter_Video(Video_path, intervalles):
    """Segmente la vidéo selon les intervalles de chaque locuteur"""
    Speakers_Segments_path = dict()
    
    for speaker in intervalles.keys():
        try:
            base, ext = os.path.splitext(Video_path)
            Video_output_path = f"{base}_{speaker}{ext}"
            
            if os.path.exists(Video_output_path):
                st.warning(f"⚠️ Le fichier {Video_output_path} existe déjà.")
                Speakers_Segments_path[speaker] = Video_output_path
                continue
            
            start, end = intervalles[speaker]
            start = round(start, 2)
            end = round(end, 2)
            
            Segmentation.segmenter(Video_path, start, end, Video_output_path)
            Speakers_Segments_path[speaker] = Video_output_path
            
        except Exception as e:
            st.error(f"❌ Erreur pour {speaker}: {e}")
    
    return Speakers_Segments_path

def generer_resume(speakers_dict: dict, PROMPT_RESUME) -> str:
    """Génère le résumé avec le LLM"""
    llm, ok = LLM_utils.initialize()

    if not ok or llm is None:
        raise RuntimeError("Échec de l'initialisation du LLM")

    prompt_final = PROMPT_RESUME.replace("{{SPEAKERS_DICT}}", str(speakers_dict))
    response = llm.invoke(prompt_final)

    if response is None or not hasattr(response, "content"):
        raise RuntimeError("Réponse invalide du LLM")

    return response.content

def Rapport_PDF(resume, speakers_dict, duration, repertoire, date, pdf_repo):
    """Génère le rapport PDF final"""
    repertoire_images = repertoire 
    os.makedirs(repertoire_images, exist_ok=True)
    
    succes = generer_rapport_reunion(
        date=date,
        duree_minutes=duration,
        repertoire_images=repertoire_images,
        resume=resume,
        speakers_dict=speakers_dict,
        fichier_sortie=pdf_repo
    )
    
    return succes

# ========== INTERFACE STREAMLIT ==========

# Header
st.markdown('<h1 class="main-header">🎙️ Assistant Intelligent de Compte-rendu de Réunion</h1>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Analysez vos réunions avec IA : transcription automatique, reconnaissance faciale et génération de rapports</p>', unsafe_allow_html=True)

# --- BARRE LATÉRALE --- 
with st.sidebar:
    st.image("https://cdn-icons-png.flaticon.com/512/3281/3281307.png", width=100)
    st.header("⚙️ Configuration")
    
    # Onglets pour organiser les paramètres
    tab1, tab2, tab3 = st.tabs(["📅 Réunion", "👥 Participants", "📊 Export"])
    
    with tab1:
        date_reunion = st.date_input("Date de la réunion", datetime.now())
        date_formatee = date_reunion.strftime("%d-%m-%Y")
        
        titre_reunion = st.text_input("Titre de la réunion", "Réunion d'équipe")
        
        type_reunion = st.selectbox(
            "Type de réunion",
            ["Réunion d'équipe", "Brainstorming", "Point projet", "Réunion client", "Autre"]
        )
        
        
    
    with tab2:
        repo_faces = st.text_input("📁 Dossier des visages connus", "./known_faces")
        
        if os.path.exists(repo_faces):
            known_faces = len([f for f in os.listdir(repo_faces) if f.endswith(('.jpg', '.png', '.jpeg'))])
            st.success(f"✅ {known_faces} visages connus détectés")
        else:
            st.warning("⚠️ Dossier introuvable")
            if st.button("📁 Créer le dossier"):
                os.makedirs(repo_faces, exist_ok=True)
                st.success("Dossier créé!")
        
        max_faces = st.slider("Nombre max de visages détectés", 1, 10, 5)
        debug_mode = st.checkbox("🐛 Mode debug", value=False)
    
    with tab3:
        format_export = st.multiselect(
            "Formats d'export",
            ["PDF", "JSON", "TXT"],
            default=["PDF"]
        )
        
        inclure_timestamps = st.checkbox("Inclure les timestamps", value=True)
        inclure_statistiques = st.checkbox("Inclure les statistiques", value=True)
    
    st.divider()
    
    # Historique des analyses
    st.subheader("📜 Historique")
    if st.session_state.history:
        for i, item in enumerate(reversed(st.session_state.history[-5:])):
            with st.expander(f"{item['date']} - {item['titre']}", expanded=False):
                st.write(f"⏱️ Durée: {item['duree']} min")
                st.write(f"👥 Participants: {item['participants']}")
    else:
        st.info("Aucune analyse précédente")

# --- CORPS PRINCIPAL ---
col1, col2 = st.columns([2, 1])

with col1:
    st.subheader("📹 Téléchargement de la vidéo")
    uploaded_file = st.file_uploader(
        "Glissez-déposez votre fichier vidéo ou cliquez pour parcourir",
        type=["mp4", "mov", "avi", "mkv"],
        help="Formats supportés: MP4, MOV, AVI, MKV"
    )

with col2:
    st.subheader("ℹ️ Informations")
    st.info("""
    **Étapes du traitement:**
    
    1. 📊 Analyse de la vidéo
    2. 🔊 Transcription audio
    3. ✂️ Segmentation
    4. 👤 Reconnaissance faciale
    5. 🤖 Résumé par IA
    6. 📄 Génération du rapport
    """)

# --- TRAITEMENT DE LA VIDÉO ---
if uploaded_file is not None:
    # Affichage de la vidéo uploadée
    st.divider()
    st.subheader("🎬 Prévisualisation")
    
    col_vid, col_info = st.columns([3, 1])
    
    with col_vid:
        # Sauvegarde temporaire
        tfile = tempfile.NamedTemporaryFile(delete=False, suffix='.mp4')
        tfile.write(uploaded_file.read())
        video_path = tfile.name
        st.video(video_path)
    
    with col_info:
        file_size = uploaded_file.size / (1024 * 1024)
        st.metric("📦 Taille", f"{file_size:.2f} MB")
        st.metric("📹 Format", uploaded_file.type.split('/')[-1].upper())
        
        # Calculer la durée
        try:
            duration_sec = Segmentation.get_video_duration(video_path)
            duration_min = round(duration_sec / 60, 2)
            st.metric("⏱️ Durée", f"{duration_min} min")
        except:
            st.metric("⏱️ Durée", "N/A")
    
    # Bouton d'analyse
    st.divider()
    col_btn1, col_btn2, col_btn3 = st.columns([1, 2, 1])
    
    with col_btn2:
        analyze_button = st.button("🚀 Lancer l'Analyse Complète", use_container_width=True)
    
    if analyze_button:
        try:
            # Initialiser les conteneurs
            progress_bar = st.progress(0)
            status_container = st.container()
            
            with status_container:
                st.markdown("### 🔄 Traitement en cours")
                
                # === ÉTAPE 1: Analyse durée (5%) ===
                with st.status("⏳ Analyse de la vidéo...", expanded=True) as status1:
                    progress_bar.progress(5)
                    duration_sec = Segmentation.get_video_duration(video_path)
                    duration = round(duration_sec / 60, 2)
                    st.write(f"✅ Durée détectée: **{duration} minutes** ({duration_sec}s)")
                    status1.update(label="✅ Analyse de la vidéo terminée", state="complete")
                
                # === ÉTAPE 2: Conversion & Transcription (30%) ===
                with st.status("🔊 Transcription audio...", expanded=True) as status2:
                    progress_bar.progress(15)
                    
                    
                    
                    st.write("🔄 Conversion MP4 → MP3...")
                    audio_path = Conversion.MP4_to_MP3(video_path)
                    st.write(f"✅ Audio converti: {os.path.basename(audio_path)}")
                    
                    progress_bar.progress(20)
                    st.write("🎤 Transcription en cours avec AssemblyAI...")
                    speakers_dict = Transcription.Transcrire(audio_path)
                    progress_bar.progress(30)
                    st.write(f"✅ **{len(speakers_dict)} locuteurs** détectés")
                    
                    # Afficher aperçu
                    with st.expander("👀 Aperçu de la transcription"):
                        for speaker, content in list(speakers_dict.items())[:2]:
                            st.write(f"**{speaker}:** {str(content)[:100]}...")
                    
                    status2.update(label="✅ Transcription terminée", state="complete")
                
                # === ÉTAPE 3: Segmentation (50%) ===
                with st.status("✂️ Segmentation vidéo...", expanded=True) as status3:
                    progress_bar.progress(35)
                    st.write("📍 Calcul des intervalles...")
                    intervalles = Intervalle(speakers_dict)
                    st.write(f"✅ {len(intervalles)} intervalles identifiés")
                    
                    progress_bar.progress(40)
                    st.write("⏲️ Optimisation des intervalles (max 10s)...")
                    intervalles = Retrecir_intervalles(intervalles)
                    
                    # Afficher les intervalles
                    with st.expander("📊 Détail des intervalles"):
                        for speaker, (start, end) in intervalles.items():
                            st.write(f"• **{speaker}**: {start:.2f}s → {end:.2f}s ({end-start:.2f}s)")
                    
                    progress_bar.progress(45)
                    st.write("✂️ Découpage de la vidéo en segments...")
                    segments_dict = Segmenter_Video(video_path, intervalles)
                    progress_bar.progress(50)
                    st.write(f"✅ **{len(segments_dict)} segments** créés")
                    
                    status3.update(label="✅ Segmentation terminée", state="complete")
                
                # === ÉTAPE 4: Reconnaissance faciale (75%) ===
                with st.status("👤 Reconnaissance faciale...", expanded=True) as status4:
                    progress_bar.progress(55)
                    
                    output_dir = 'unknown_faces'
                    os.makedirs(output_dir, exist_ok=True)
                    
                    detection_results = {}
                    for idx, (spkr, seg_path) in enumerate(segments_dict.items()):
                        progress = 55 + int((idx / len(segments_dict)) * 15)
                        progress_bar.progress(progress)
                        
                        st.write(f"🔍 Détection pour **{spkr}**...")
                        image_path = os.path.join(output_dir, f'{spkr}.jpg')
                        
                        detector = SpeakerDetector(debug=debug_mode, max_faces=max_faces)
                        photo_path = detector.detect_speaker(seg_path, image_path)
                        
                        if photo_path:
                            detection_results[spkr] = photo_path
                            st.write(f"  ✅ Visage détecté et sauvegardé")
                        else:
                            st.write(f"  ⚠️ Aucun visage détecté")
                    
                    progress_bar.progress(70)
                    st.write("🔍 Identification des participants...")
                    reconnaissance = ReconnaissanceFaciale()
                    resultats = reconnaissance.identifier_locuteurs(repo_faces, output_dir)
                    
                    # Mapping des noms
                    mapped_sans_ext = {os.path.splitext(k)[0]: v for k, v in resultats.items()}
                    new_speakers_dict = {mapped_sans_ext.get(k, k): v for k, v in speakers_dict.items()}
                    
                    progress_bar.progress(75)
                    st.write(f"✅ **{len(new_speakers_dict)} participants** identifiés")
                    
                    # Afficher les correspondances
                    with st.expander("🎭 Correspondances des participants"):
                        for old_name, new_name in mapped_sans_ext.items():
                            if old_name != new_name:
                                st.write(f"• {old_name} → **{new_name}**")
                    
                    status4.update(label="✅ Reconnaissance faciale terminée", state="complete")
                
                # === ÉTAPE 5: Résumé IA (90%) ===
                with st.status("🤖 Génération du résumé par IA...", expanded=True) as status5:
                    progress_bar.progress(80)
                    
                    st.write("📖 Chargement du prompt...")
                    with open("src/Prompt_Resume.txt", "r", encoding="utf-8") as f:
                        PROMPT_RESUME = f.read()
                    
                    progress_bar.progress(85)
                    st.write("🧠 Génération du résumé avec le LLM...")
                    resume = generer_resume(new_speakers_dict, PROMPT_RESUME)
                    progress_bar.progress(90)
                    st.write(f"✅ Résumé généré ({len(resume)} caractères)")
                    
                    status5.update(label="✅ Résumé généré", state="complete")
                
                # === ÉTAPE 6: Génération des exports (100%) ===
                with st.status("📄 Création des rapports...", expanded=True) as status6:
                    progress_bar.progress(92)
                    
                    # Préparer les chemins
                    base_name = os.path.splitext(uploaded_file.name)[0]
                    exports = {}
                    
                    # PDF
                    if "PDF" in format_export:
                        st.write("📄 Génération du PDF...")
                        pdf_output = f"Rapport_{base_name}_{date_formatee}.pdf"
                        succes = Rapport_PDF(resume, new_speakers_dict, duration, repo_faces, date_formatee, pdf_output)
                        if succes:
                            exports['pdf'] = pdf_output
                            st.write("  ✅ PDF généré")
                        else:
                            st.write("  ⚠️ Erreur lors de la génération du PDF")
                    
                    progress_bar.progress(95)
                    
                    # JSON
                    if "JSON" in format_export:
                        st.write("📊 Génération du JSON...")
                        json_output = f"Rapport_{base_name}_{date_formatee}.json"
                        json_data = {
                            "date": date_formatee,
                            "titre": titre_reunion,
                            "type": type_reunion,
                            "duree_minutes": duration,
                            "participants": list(new_speakers_dict.keys()),
                            "resume": resume,
                            "transcription": {k: str(v) for k, v in new_speakers_dict.items()},
                            "intervalles": {k: {"debut": v[0], "fin": v[1]} for k, v in intervalles.items()} if inclure_timestamps else {}
                        }
                        with open(json_output, 'w', encoding='utf-8') as f:
                            json.dump(json_data, f, ensure_ascii=False, indent=2)
                        exports['json'] = json_output
                        st.write("  ✅ JSON généré")
                    
                    progress_bar.progress(97)
                    
                    # TXT
                    if "TXT" in format_export:
                        st.write("📝 Génération du TXT...")
                        txt_output = f"Rapport_{base_name}_{date_formatee}.txt"
                        with open(txt_output, 'w', encoding='utf-8') as f:
                            f.write(f"╔══════════════════════════════════════╗\n")
                            f.write(f"║      RAPPORT DE RÉUNION              ║\n")
                            f.write(f"╚══════════════════════════════════════╝\n\n")
                            f.write(f"📅 Date: {date_formatee}\n")
                            f.write(f"📋 Titre: {titre_reunion}\n")
                            f.write(f"🏷️  Type: {type_reunion}\n")
                            f.write(f"⏱️  Durée: {duration} minutes\n")
                            f.write(f"👥 Participants: {', '.join(new_speakers_dict.keys())}\n\n")
                            f.write(f"{'='*60}\n")
                            f.write(f"RÉSUMÉ\n")
                            f.write(f"{'='*60}\n\n")
                            f.write(f"{resume}\n\n")
                            f.write(f"{'='*60}\n")
                            f.write(f"TRANSCRIPTION COMPLÈTE\n")
                            f.write(f"{'='*60}\n\n")
                            for speaker, text in new_speakers_dict.items():
                                f.write(f"\n┌─ {speaker} ─{'─'*(55-len(speaker))}┐\n")
                                f.write(f"{text}\n")
                                f.write(f"└{'─'*58}┘\n")
                        exports['txt'] = txt_output
                        st.write("  ✅ TXT généré")
                    
                    progress_bar.progress(100)
                    status6.update(label="✅ Rapports générés", state="complete")
            
            # === SAUVEGARDE HISTORIQUE ===
            st.session_state.history.append({
                'date': date_formatee,
                'titre': titre_reunion,
                'duree': duration,
                'participants': len(new_speakers_dict)
            })
            
            st.session_state.current_analysis = {
                'resume': resume,
                'speakers': new_speakers_dict,
                'duration': duration,
                'exports': exports,
                'intervalles': intervalles
            }
            
            # === AFFICHAGE DES RÉSULTATS ===
            st.balloons()
            st.success("🎉 Analyse terminée avec succès!")
            
            st.divider()
            
            # Métriques principales
            st.subheader("📊 Statistiques de la réunion")
            col_m1, col_m2, col_m3, col_m4 = st.columns(4)
            
            with col_m1:
                st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                st.metric("⏱️ Durée", f"{duration} min")
                st.markdown('</div>', unsafe_allow_html=True)
            
            with col_m2:
                st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                st.metric("👥 Participants", len(new_speakers_dict))
                st.markdown('</div>', unsafe_allow_html=True)
            
            with col_m3:
                total_words = sum(len(str(text).split()) for text in new_speakers_dict.values())
                st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                st.metric("💬 Mots", total_words)
                st.markdown('</div>', unsafe_allow_html=True)
            
            with col_m4:
                st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                st.metric("📄 Exports", len(exports))
                st.markdown('</div>', unsafe_allow_html=True)
            
            st.divider()
            
            # Résultats détaillés
            tab_resume, tab_transcript, tab_stats, tab_timeline = st.tabs(
                ["📝 Résumé", "💬 Transcription", "📈 Statistiques", "⏱️ Timeline"]
            )
            
            with tab_resume:
                st.markdown("### 📝 Résumé de la réunion")
                st.markdown(f"**Date:** {date_formatee} | **Type:** {type_reunion}")
                st.markdown("---")
                st.write(resume)
            
            with tab_transcript:
                st.markdown("### 💬 Transcription complète")
                for speaker, text in new_speakers_dict.items():
                    with st.expander(f"👤 {speaker}", expanded=False):
                        st.write(text)
                        word_count = len(str(text).split())
                        st.caption(f"📊 {word_count} mots")
            
            with tab_stats:
                if inclure_statistiques:
                    st.markdown("### 📈 Analyse détaillée")
                    
                    import pandas as pd
                    
                    # Temps de parole
                    word_counts = {speaker: len(str(text).split()) for speaker, text in new_speakers_dict.items()}
                    df = pd.DataFrame(list(word_counts.items()), columns=['Participant', 'Mots'])
                    df['Pourcentage'] = (df['Mots'] / df['Mots'].sum() * 100).round(1)
                    
                    col_c1, col_c2 = st.columns(2)
                    
                    with col_c1:
                        st.markdown("**📊 Répartition de la parole**")
                        st.bar_chart(df.set_index('Participant')['Mots'])
                    
                    with col_c2:
                        st.markdown("**📋 Détails par participant**")
                        st.dataframe(df, use_container_width=True, hide_index=True)
                    
                    # Statistiques globales
                    st.markdown("---")
                    col_s1, col_s2, col_s3 = st.columns(3)
                    with col_s1:
                        st.metric("📏 Mots/minute", f"{int(df['Mots'].sum() / duration)}")
                    with col_s2:
                        most_active = df.loc[df['Mots'].idxmax(), 'Participant']
                        st.metric("🎤 Plus actif", most_active)
                    with col_s3:
                        avg_words = int(df['Mots'].mean())
                        st.metric("📊 Moyenne mots", avg_words)
            
            with tab_timeline:
                st.markdown("### ⏱️ Chronologie des interventions")
                if inclure_timestamps:
                    for speaker, (start, end) in intervalles.items():
                        col_t1, col_t2 = st.columns([3, 1])
                        with col_t1:
                            st.write(f"**👤 {speaker}**")
                        with col_t2:
                            st.caption(f"{start:.1f}s → {end:.1f}s")
                        st.progress((end - start) / 10)  # Barre proportionnelle
                else:
                    st.info("Les timestamps ne sont pas inclus dans cette analyse")
            
            st.divider()
            
            # Téléchargements
            st.subheader("📥 Télécharger les rapports")
            
            if exports:
                cols = st.columns(len(exports))
                
                for idx, (format_type, file_path) in enumerate(exports.items()):
                    with cols[idx]:
                        if os.path.exists(file_path):
                            with open(file_path, "rb") as f:
                                mime_types = {
                                    'pdf': 'application/pdf',
                                    'json': 'application/json',
                                    'txt': 'text/plain'
                                }
                                icon = {'pdf': '📄', 'json': '📊', 'txt': '📝'}
                                
                                st.download_button(
                                    label=f"{icon[format_type]} {format_type.upper()}",
                                    data=f,
                                    file_name=os.path.basename(file_path),
                                    mime=mime_types[format_type],
                                    use_container_width=True
                                )
            else:
                st.warning("Aucun rapport disponible")
        
        except Exception as e:
            st.error(f"⚠️ Une erreur critique est survenue lors de l'analyse : {str(e)}")
            st.info("Conseil : Vérifiez vos clés d'API, votre connexion internet et le format de votre vidéo.")
            if debug_mode:
                st.exception(e)

# --- PIED DE PAGE ---
st.divider()
footer_col1, footer_col2, footer_col3 = st.columns([1, 2, 1])

with footer_col2:
    st.markdown("""
        <div style='text-align: center; color: #888; font-size: 0.8rem;'>
            <p>Réalisé Par : LAHLIL Marouane & DARHAMI Khawla </p>
            <p>© 2026 - Système de Rapport Automatisé</p>
        </div>
    """, unsafe_allow_html=True)

# Gestion du nettoyage des fichiers temporaires (optionnel)
if st.sidebar.button("🧹 Nettoyer les fichiers temporaires"):
    temp_dir = 'unknown_faces'
    if os.path.exists(temp_dir):
        import shutil
        shutil.rmtree(temp_dir)
        st.sidebar.success("Fichiers temporaires supprimés")