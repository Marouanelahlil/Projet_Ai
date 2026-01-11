from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm, mm
from reportlab.lib import colors
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, 
                                TableStyle, PageBreak, Image, KeepTogether)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.pdfgen import canvas
from datetime import datetime, timedelta
import os
from pathlib import Path


class RapportReunion:

    
    def __init__(self, fichier_sortie: str = "rapport_reunion.pdf"):
        self.fichier_sortie = fichier_sortie
        self.doc = SimpleDocTemplate(
            fichier_sortie,
            pagesize=A4,
            leftMargin=2*cm,
            rightMargin=2*cm,
            topMargin=2.5*cm,
            bottomMargin=2*cm
        )
        self.story = []
        self.styles = getSampleStyleSheet()
        self._creer_styles()
        
    def _creer_styles(self):
        """Crée les styles personnalisés"""
        
        # Titre principal
        self.styles.add(ParagraphStyle(
            name='TitreRapport',
            parent=self.styles['Heading1'],
            fontSize=22,
            textColor=colors.HexColor('#1a365d'),
            alignment=TA_CENTER,
            spaceAfter=20,
            fontName='Helvetica-Bold'
        ))
        
        # Sous-titre
        self.styles.add(ParagraphStyle(
            name='SousTitre',
            parent=self.styles['Normal'],
            fontSize=12,
            textColor=colors.HexColor('#4a5568'),
            alignment=TA_CENTER,
            spaceAfter=25,
            fontName='Helvetica'
        ))
        
        # Section principale
        self.styles.add(ParagraphStyle(
            name='SectionPrincipale',
            parent=self.styles['Heading2'],
            fontSize=15,
            textColor=colors.HexColor('#2c5282'),
            spaceAfter=10,
            spaceBefore=15,
            fontName='Helvetica-Bold',
            borderWidth=0,
            borderColor=colors.HexColor('#2c5282'),
            borderPadding=5,
            backColor=colors.HexColor('#ebf8ff')
        ))
        
        # Sous-section
        self.styles.add(ParagraphStyle(
            name='SousSection',
            parent=self.styles['Heading3'],
            fontSize=13,
            textColor=colors.HexColor('#2d3748'),
            spaceAfter=8,
            spaceBefore=10,
            fontName='Helvetica-Bold'
        ))
        
        # Corps de texte
        self.styles.add(ParagraphStyle(
            name='CorpsTexte',
            parent=self.styles['Normal'],
            fontSize=10,
            alignment=TA_JUSTIFY,
            spaceAfter=8,
            leading=14,
            textColor=colors.HexColor('#2d3748')
        ))
        
        # Citation
        self.styles.add(ParagraphStyle(
            name='Citation',
            parent=self.styles['Normal'],
            fontSize=9,
            alignment=TA_JUSTIFY,
            leftIndent=15,
            rightIndent=15,
            spaceAfter=8,
            leading=12,
            textColor=colors.HexColor('#4a5568'),
            fontName='Helvetica-Oblique',
            backColor=colors.HexColor('#f7fafc'),
            borderWidth=1,
            borderColor=colors.HexColor('#cbd5e0'),
            borderPadding=8
        ))
        
        # Info métadonnées
        self.styles.add(ParagraphStyle(
            name='InfoMeta',
            parent=self.styles['Normal'],
            fontSize=10,
            spaceAfter=5,
            textColor=colors.HexColor('#4a5568')
        ))
        
        # Nom participant
        self.styles.add(ParagraphStyle(
            name='NomParticipant',
            parent=self.styles['Normal'],
            fontSize=11,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold',
            textColor=colors.HexColor('#2c5282'),
            spaceAfter=3
        ))
        
        # Rôle participant
        self.styles.add(ParagraphStyle(
            name='RoleParticipant',
            parent=self.styles['Normal'],
            fontSize=9,
            alignment=TA_CENTER,
            textColor=colors.HexColor('#718096')
        ))
    
    def _formater_duree(self, minutes: int) -> str:
        
        heures = minutes // 60
        mins = minutes % 60
        if heures > 0:
            return f"{heures}h{mins:02d}min"
        return f"{mins}min"
    
    def ajouter_en_tete(self, date: str, duree_minutes: int):

        # Titre principal
        self.story.append(Paragraph("RAPPORT DE RÉUNION", self.styles['TitreRapport']))
        
        # Informations de la réunion
        duree_str = self._formater_duree(duree_minutes)
        
        # Formater la date
        try:
            if '-' in date:
                date_obj = datetime.strptime(date, "%Y-%m-%d")
            else:
                date_obj = datetime.strptime(date, "%d/%m/%Y")
            date_formatee = date_obj.strftime("%d %B %Y")
        except:
            date_formatee = date
        
        info_reunion = f"<b>Date:</b> {date_formatee} • <b>Durée:</b> {duree_str}"
        self.story.append(Paragraph(info_reunion, self.styles['SousTitre']))
        
        # Ligne de séparation
        self.story.append(Spacer(1, 0.3*cm))
    
    def ajouter_participants(self, repertoire_images: str, speakers_dict: dict):

        self.story.append(Paragraph("PARTICIPANTS", self.styles['SectionPrincipale']))
        self.story.append(Spacer(1, 0.3*cm))
        
        # Créer une grille de participants
        participants_data = []
        row = []
        
        for idx, (nom, interventions) in enumerate(speakers_dict.items()):
            # Chercher l'image du participant
            chemin_image = self._trouver_image_participant(repertoire_images, nom)
            
            # Créer la cellule du participant
            cellule = []
            
            # Image
            if chemin_image and os.path.exists(chemin_image):
                try:
                    img = Image(chemin_image, width=5.5*cm, height=4*cm)
                    cellule.append(img)
                except:
                    # Image par défaut ou placeholder
                    cellule.append(Paragraph("📷", self.styles['NomParticipant']))
            else:
                # Placeholder si pas d'image
                cellule.append(Paragraph("👤", self.styles['NomParticipant']))
            
            # Nom
            cellule.append(Spacer(1, 0.4*cm))
            cellule.append(Paragraph(nom, self.styles['NomParticipant']))
            
            # Nombre d'interventions
            nb_interventions = len(interventions)
            role_text = f"{nb_interventions} intervention{'s' if nb_interventions > 1 else ''}"
            cellule.append(Paragraph(role_text, self.styles['RoleParticipant']))
            
            row.append(cellule)
            
            # 2 participants par ligne
            if len(row) == 2 or idx == len(speakers_dict) - 1:
                participants_data.append(row)
                row = []
        
        # Créer le tableau des participants
        if participants_data:
            # Compléter la dernière ligne si nécessaire
            if len(participants_data[-1]) < 2:
                while len(participants_data[-1]) < 2:
                    participants_data[-1].append("")
            
            table = Table(participants_data, colWidths=[8.5*cm, 8.5*cm])
            table.setStyle(TableStyle([
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('LEFTPADDING', (0, 0), (-1, -1), 15),
                ('RIGHTPADDING', (0, 0), (-1, -1), 15),
                ('TOPPADDING', (0, 0), (-1, -1), 15),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 15),
            ]))
            
            self.story.append(table)
        
        self.story.append(Spacer(1, 0.8*cm))
    
    def _trouver_image_participant(self, repertoire: str, nom_participant: str) -> str:

        if not os.path.exists(repertoire):
            return None
        
        # Extensions d'image supportées
        extensions = ['.jpg', '.jpeg', '.png', '.gif', '.bmp']
        
        # Normaliser le nom
        nom_normalise = nom_participant.lower().replace(' ', '_').replace("'", '')
        
        # Chercher l'image
        for fichier in os.listdir(repertoire):
            nom_fichier = os.path.splitext(fichier)[0].lower()
            extension = os.path.splitext(fichier)[1].lower()
            
            if extension in extensions:
                if nom_normalise in nom_fichier or nom_fichier in nom_normalise:
                    return os.path.join(repertoire, fichier)
        
        return None
    
    def ajouter_resume(self, resume_text: str):

        # Parser le texte markdown
        sections = self._parser_resume_markdown(resume_text)
        
        for titre_section, contenu in sections.items():
            # Ajouter le titre de section
            self.story.append(Paragraph(titre_section.upper(), self.styles['SectionPrincipale']))
            self.story.append(Spacer(1, 0.2*cm))
            
            # Ajouter le contenu
            if contenu.strip():
                # Découper en paragraphes
                paragraphes = contenu.split('\n\n')
                for para in paragraphes:
                    if para.strip():
                        self.story.append(Paragraph(para.strip(), self.styles['CorpsTexte']))
                        self.story.append(Spacer(1, 0.15*cm))
            
            self.story.append(Spacer(1, 0.3*cm))
    
    def _parser_resume_markdown(self, texte: str) -> dict:
        
        sections = {}
        section_courante = "Introduction"
        contenu_courant = []
        
        lignes = texte.split('\n')
        
        for ligne in lignes:
            # Détecter les titres markdown (** ou ##)
            if ligne.startswith('**') and ligne.endswith('**'):
                # Sauvegarder la section précédente
                if contenu_courant:
                    sections[section_courante] = '\n'.join(contenu_courant)
                
                # Nouvelle section
                section_courante = ligne.strip('*').strip()
                contenu_courant = []
            else:
                if ligne.strip():
                    contenu_courant.append(ligne)
        
        # Ajouter la dernière section
        if contenu_courant:
            sections[section_courante] = '\n'.join(contenu_courant)
        
        return sections
    
    def ajouter_interventions(self, speakers_dict: dict):

        self.story.append(PageBreak())
        self.story.append(Paragraph("INTERVENTIONS DÉTAILLÉES", self.styles['SectionPrincipale']))
        self.story.append(Spacer(1, 0.4*cm))
        
        for nom_participant, interventions in speakers_dict.items():
            # Nom du participant
            self.story.append(Paragraph(f"🗣️ {nom_participant}", self.styles['SousSection']))
            
            # Chaque intervention
            for idx, (texte, start, end) in enumerate(interventions, 1):
                # Timestamp
                duree = end - start
                timestamp = f"[{self._secondes_vers_temps(start)} - {self._secondes_vers_temps(end)}] ({duree:.1f}s)"
                
                # Créer le contenu de l'intervention
                intervention_html = f'<font color="#718096"><i>{timestamp}</i></font><br/>{texte}'
                
                self.story.append(Paragraph(intervention_html, self.styles['Citation']))
                self.story.append(Spacer(1, 0.2*cm))
            
            self.story.append(Spacer(1, 0.4*cm))
    
    def _secondes_vers_temps(self, secondes: float) -> str:
        
        minutes = int(secondes // 60)
        secs = int(secondes % 60)
        return f"{minutes:02d}:{secs:02d}"
    
    def generer(self) -> bool:
        
        try:
            print(f"\n{'='*70}")
            print(f"📄 GÉNÉRATION DU RAPPORT DE RÉUNION")
            print('='*70)
            print("⏳ Création en cours...")
            
            self.doc.build(self.story)
            
            if os.path.exists(self.fichier_sortie):
                taille = os.path.getsize(self.fichier_sortie)
                print(f"\n✅ Rapport généré avec succès !")
                print(f"📁 Fichier : {self.fichier_sortie}")
                print(f"📊 Taille  : {taille:,} octets ({taille/1024:.1f} KB)")
                print('='*70)
                return True
            else:
                print("❌ Erreur : Le fichier n'a pas été créé")
                return False
                
        except Exception as e:
            print(f"❌ Erreur lors de la génération : {e}")
            import traceback
            traceback.print_exc()
            return False


def generer_rapport_reunion(date: str, 
                            duree_minutes: int,
                            repertoire_images: str,
                            resume: str,
                            speakers_dict: dict,
                            fichier_sortie: str = "rapport_reunion.pdf") -> bool:

    rapport = RapportReunion(fichier_sortie)
    
    # En-tête
    rapport.ajouter_en_tete(date, duree_minutes)
    
    # Participants
    rapport.ajouter_participants(repertoire_images, speakers_dict)
    
    # Résumé
    rapport.ajouter_resume(resume)
    
    # Interventions détaillées
    rapport.ajouter_interventions(speakers_dict)
    
    # Générer
    return rapport.generer()