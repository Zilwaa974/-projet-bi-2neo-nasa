from docx import Document
from docx.shared import Pt, RGBColor, Inches, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import copy

doc = Document()

# ── Marges ──────────────────────────────────────────────────────────────────
for section in doc.sections:
    section.top_margin    = Cm(2)
    section.bottom_margin = Cm(2)
    section.left_margin   = Cm(2.5)
    section.right_margin  = Cm(2.5)

# ── Styles helpers ───────────────────────────────────────────────────────────
def set_cell_bg(cell, hex_color):
    tc   = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd  = OxmlElement('w:shd')
    shd.set(qn('w:val'),   'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'),  hex_color)
    tcPr.append(shd)

def set_cell_borders(cell, border_color='AAAAAA'):
    tc   = cell._tc
    tcPr = tc.get_or_add_tcPr()
    borders = OxmlElement('w:tcBorders')
    for side in ('top', 'left', 'bottom', 'right'):
        b = OxmlElement(f'w:{side}')
        b.set(qn('w:val'),   'single')
        b.set(qn('w:sz'),    '4')
        b.set(qn('w:space'), '0')
        b.set(qn('w:color'), border_color)
        borders.append(b)
    tcPr.append(borders)

def header_row(table, texts, bg='1F4E79', fg='FFFFFF'):
    row = table.rows[0]
    for i, text in enumerate(texts):
        cell = row.cells[i]
        cell.text = ''
        p    = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run  = p.add_run(text)
        run.bold      = True
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor.from_string(fg)
        set_cell_bg(cell, bg)
        set_cell_borders(cell, '1F4E79')

def add_table_row(row, values, bold_first=False, bg=None, center_from=1):
    for i, val in enumerate(values):
        cell = row.cells[i]
        cell.text = ''
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i >= center_from else WD_ALIGN_PARAGRAPH.LEFT
        run = p.add_run(str(val))
        run.font.size = Pt(9)
        if bold_first and i == 0:
            run.bold = True
        if bg:
            set_cell_bg(cell, bg)
        set_cell_borders(cell)

# ── Titre principal ──────────────────────────────────────────────────────────
title = doc.add_paragraph()
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = title.add_run('TP1 — Système d\'Aide à l\'Information')
run.bold      = True
run.font.size = Pt(16)
run.font.color.rgb = RGBColor(0x1F, 0x4E, 0x79)

sub = doc.add_paragraph()
sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
run2 = sub.add_run('Étude de cas : Laboratoire pharmaceutique')
run2.font.size = Pt(12)
run2.font.color.rgb = RGBColor(0x40, 0x40, 0x40)

run3 = sub.add_run('\nVEERAPEN Ryan — Bachelor 3 IPSA')
run3.font.size = Pt(10)
run3.italic = True
run3.font.color.rgb = RGBColor(0x70, 0x70, 0x70)

doc.add_paragraph()

# ════════════════════════════════════════════════════════════════════════════
# 1. INVENTAIRE DES APPLICATIONS
# ════════════════════════════════════════════════════════════════════════════
h1 = doc.add_paragraph()
r  = h1.add_run('1. Inventaire des applications')
r.bold = True; r.font.size = Pt(13); r.font.color.rgb = RGBColor(0x1F,0x4E,0x79)

intro = doc.add_paragraph(
    'Classification des 10 applications selon leur type (Référentiel / Opérationnel / Décisionnel) '
    'et leur rythme de mise à jour.'
)
intro.runs[0].font.size = Pt(10)

cols  = ['Application', 'Référentiel', 'Opérationnel', 'Décisionnel', 'Rythme de mise à jour']
widths= [Cm(3.8), Cm(2.5), Cm(2.8), Cm(2.5), Cm(5.9)]

apps = [
    ('App1 — Force de vente',          '',  '✓', '',  'Quotidien (sync auto dès réseau dispo)'),
    ('App2 — Demandes d\'échantillons','',  '✓', '',  'À la demande / temps réel'),
    ('App3 — Centre d\'appel + vue 360°','','✓', '',  'Temps réel'),
    ('App4 — Catalogue produits',      '✓', '',  '',  'Ponctuel (mise à jour fiche produit)'),
    ('App5 — Opérations marketing',    '',  '✓', '',  'À la demande'),
    ('App6 — Tableaux de bord',        '',  '',  '✓', 'Mensuel (données ventes externes)'),
    ('App7 — ETL / Base centrale',     '',  '',  '✓', 'Quotidien (traitement nocturne)'),
    ('App8 — Portail WEB médecins',    '',  '✓', '',  'Temps réel'),
    ('App9 — Rapports parts de marché','',  '',  '✓', 'Mensuel'),
    ('App10 — Référentiel médecins/délégués','✓','','','Périodique (màj tiers externe)'),
]

tbl = doc.add_table(rows=1 + len(apps), cols=5)
tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, w in enumerate(widths):
    for row in tbl.rows:
        row.cells[i].width = w

header_row(tbl, cols)
for ri, (app, ref, ope, dec, rythme) in enumerate(apps):
    row = tbl.rows[ri+1]
    bg  = 'EBF3FB' if ri % 2 == 0 else 'FFFFFF'
    add_table_row(row, [app, ref, ope, dec, rythme], bold_first=True, bg=bg, center_from=1)

doc.add_paragraph()

# Légende
leg = doc.add_paragraph()
leg.add_run('Logique de classification — ').bold = True
leg.runs[0].font.size = Pt(9)
items = [
    ('Référentiel', 'données stables (qui ? quoi ?) → App4 (produits), App10 (médecins, secteurs)'),
    ('Opérationnel', 'transactions métier du quotidien → App1, 2, 3, 5, 8'),
    ('Décisionnel', 'analyse, reporting, ETL → App6, 7, 9'),
]
for label, desc in items:
    p = doc.add_paragraph(style='List Bullet')
    r1 = p.add_run(label + ' : ')
    r1.bold = True; r1.font.size = Pt(9)
    r2 = p.add_run(desc)
    r2.font.size = Pt(9)

doc.add_paragraph()

# ════════════════════════════════════════════════════════════════════════════
# 2. MATRICE DU BUS DÉCISIONNEL
# ════════════════════════════════════════════════════════════════════════════
h1 = doc.add_paragraph()
r  = h1.add_run('2. Matrice du Bus Décisionnel')
r.bold = True; r.font.size = Pt(13); r.font.color.rgb = RGBColor(0x1F,0x4E,0x79)

doc.add_paragraph(
    'Distinction des processus métiers (lignes) et des axes d\'analyse — dimensions conformes (colonnes).'
).runs[0].font.size = Pt(10)

dim_cols = ['Processus métier', 'Médecin', 'Produit', 'Délégué', 'Secteur', 'Temps', 'Op. Marketing']
dim_widths = [Cm(4.5), Cm(1.8), Cm(1.8), Cm(1.8), Cm(1.8), Cm(1.8), Cm(2.5)]

bus_data = [
    ('Visites médicales',         '✓','✓','✓','✓','✓',''),
    ('Demandes d\'échantillons',  '✓','✓','','✓','✓',''),
    ('Opérations marketing',      '✓','✓','','✓','✓','✓'),
    ('Ventes',                    '','✓','','✓','✓',''),
    ('Appels centre d\'appel',    '✓','✓','','','✓',''),
]

tbl2 = doc.add_table(rows=1 + len(bus_data), cols=7)
tbl2.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, w in enumerate(dim_widths):
    for row in tbl2.rows:
        row.cells[i].width = w

header_row(tbl2, dim_cols)
for ri, row_data in enumerate(bus_data):
    row = tbl2.rows[ri+1]
    bg  = 'EBF3FB' if ri % 2 == 0 else 'FFFFFF'
    add_table_row(row, list(row_data), bold_first=True, bg=bg, center_from=1)

doc.add_paragraph()
note = doc.add_paragraph()
r = note.add_run('Dimensions conformes (partagées entre plusieurs processus) : ')
r.bold = True; r.font.size = Pt(9)
r2 = note.add_run('Médecin, Produit, Secteur, Temps — ce sont les piliers de l\'entrepôt de données.')
r2.font.size = Pt(9)

doc.add_paragraph()

# ── Zoom App6 ────────────────────────────────────────────────────────────────
h2 = doc.add_paragraph()
r  = h2.add_run('Zoom — Matrice du Bus Décisionnel : Application 6')
r.bold = True; r.font.size = Pt(11); r.font.color.rgb = RGBColor(0x1F,0x4E,0x79)

doc.add_paragraph(
    'App6 étant l\'application décisionnelle centrale, on détaille ses processus métiers propres '
    'et les dimensions qu\'elle mobilise.'
).runs[0].font.size = Pt(10)

app6_cols   = ['Processus métier (App6)', 'Produit', 'Secteur', 'Temps', 'Op. Marketing', 'Médecin']
app6_widths = [Cm(5.5), Cm(2), Cm(2), Cm(2), Cm(2.8), Cm(2.2)]

app6_data = [
    ('Analyse des ventes',              '✓','✓','✓','',''),
    ('Analyse des opérations marketing','✓','✓','✓','✓','✓'),
    ('Corrélation ventes / marketing',  '✓','✓','✓','✓','✓'),
]

tbl_app6 = doc.add_table(rows=1 + len(app6_data), cols=6)
tbl_app6.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, w in enumerate(app6_widths):
    for row in tbl_app6.rows:
        row.cells[i].width = w

header_row(tbl_app6, app6_cols, bg='2E74B5')
for ri, row_data in enumerate(app6_data):
    row = tbl_app6.rows[ri+1]
    bg  = 'EBF3FB' if ri % 2 == 0 else 'FFFFFF'
    add_table_row(row, list(row_data), bold_first=True, bg=bg, center_from=1)

doc.add_paragraph()

app6_notes = [
    ('Analyse des ventes',
     'données achetées à l\'externe → boîtes vendues par Produit, Secteur et Temps. '
     'Pas de Médecin ni d\'Opération car c\'est une donnée agrégée externe.'),
    ('Analyse des opérations marketing',
     'taux de participation des médecins → on sait quel Médecin a participé à quelle Opération, '
     'pour quel Produit, dans quel Secteur, à quelle date.'),
    ('Corrélation ventes / marketing',
     'objectif central d\'App6 : croiser les deux processus sur les dimensions communes '
     'Produit, Secteur, Temps (sur 5 ans) avec le type d\'Opération marketing comme axe de comparaison.'),
]
for label, desc in app6_notes:
    p = doc.add_paragraph(style='List Bullet')
    r1 = p.add_run(label + ' : ')
    r1.bold = True; r1.font.size = Pt(9)
    r2 = p.add_run(desc)
    r2.font.size = Pt(9)

doc.add_paragraph()

# ════════════════════════════════════════════════════════════════════════════
# 3. GRILLE DE PRIORISATION
# ════════════════════════════════════════════════════════════════════════════
h1 = doc.add_paragraph()
r  = h1.add_run('3. Grille de priorisation')
r.bold = True; r.font.size = Pt(13); r.font.color.rgb = RGBColor(0x1F,0x4E,0x79)

doc.add_paragraph(
    'Critères notés de 1 (faible) à 3 (fort). Priorité 1 = à implémenter en premier.'
).runs[0].font.size = Pt(10)

prio_cols  = ['Processus', 'Impact\nmétier', 'Données\ndisponibles', 'Simplicité', 'Urgence', 'Total\n/12', 'Priorité']
prio_widths= [Cm(4.8), Cm(1.8), Cm(2.2), Cm(1.8), Cm(1.8), Cm(1.5), Cm(1.8)]

prio_data = [
    ('Visites médicales',              '3','3','3','2','11','1'),
    ('Opérations marketing & Ventes',  '3','2','2','3','10','1'),
    ('Demandes d\'échantillons',       '2','3','3','2','10','2'),
    ('Appels centre d\'appel',         '1','2','2','1','6', '3'),
]

tbl3 = doc.add_table(rows=1 + len(prio_data), cols=7)
tbl3.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, w in enumerate(prio_widths):
    for row in tbl3.rows:
        row.cells[i].width = w

header_row(tbl3, prio_cols)
for ri, row_data in enumerate(prio_data):
    row = tbl3.rows[ri+1]
    bg  = 'EBF3FB' if ri % 2 == 0 else 'FFFFFF'
    add_table_row(row, list(row_data), bold_first=True, bg=bg, center_from=1)

doc.add_paragraph()

justifs = [
    ('Visites médicales (P1)',
     'Données riches et fiables (App1), cœur du pilotage de la force de vente. Facile à implémenter.'),
    ('Opérations Marketing & Ventes (P1)',
     'Objectif explicite d\'App6 ("mesurer l\'efficacité des opérations marketing"). '
     'Données de ventes provenant d\'un organisme externe → disponibilité plus contrainte.'),
    ('Demandes d\'échantillons (P2)',
     'Données bien structurées dans App2, mais valeur analytique moindre que les deux processus précédents.'),
    ('Appels centre d\'appel (P3)',
     'Faible valeur décisionnelle standalone, données peu structurées pour l\'analyse.'),
]
for label, desc in justifs:
    p = doc.add_paragraph(style='List Bullet')
    r1 = p.add_run(label + ' : ')
    r1.bold = True; r1.font.size = Pt(9)
    r2 = p.add_run(desc)
    r2.font.size = Pt(9)

doc.add_paragraph()

# ════════════════════════════════════════════════════════════════════════════
# 4. MODÉLISATION — SCHÉMA EN ÉTOILE
# ════════════════════════════════════════════════════════════════════════════
h1 = doc.add_paragraph()
r  = h1.add_run('4. Modélisation — Schéma en étoile')
r.bold = True; r.font.size = Pt(13); r.font.color.rgb = RGBColor(0x1F,0x4E,0x79)

doc.add_paragraph(
    'Processus central retenu : Corrélation Ventes / Opérations Marketing (objectif principal d\'App6).'
).runs[0].font.size = Pt(10)

doc.add_paragraph()

# ── Table de faits ──────────────────────────────────────────────────────────
p = doc.add_paragraph()
r = p.add_run('Table de faits centrale : FAIT_VENTES_MARKETING')
r.bold = True; r.font.size = Pt(11); r.font.color.rgb = RGBColor(0xC0,0x00,0x00)

fact_cols  = ['Clé étrangère / Mesure', 'Type', 'Description']
fact_widths= [Cm(5.5), Cm(2.5), Cm(9.5)]
fact_rows  = [
    ('id_temps (FK)',           'Clé',    'Lien vers DIM_TEMPS'),
    ('id_produit (FK)',         'Clé',    'Lien vers DIM_PRODUIT'),
    ('id_secteur (FK)',         'Clé',    'Lien vers DIM_SECTEUR'),
    ('id_medecin (FK)',         'Clé',    'Lien vers DIM_MEDECIN'),
    ('id_operation (FK)',       'Clé',    'Lien vers DIM_OPERATION_MARKETING'),
    ('nb_boites_vendues',       'Mesure', 'Nombre de boîtes vendues (données externes)'),
    ('nb_medecins_cibles',      'Mesure', 'Nombre de médecins ciblés par l\'opération'),
    ('nb_medecins_participants','Mesure', 'Nombre de médecins ayant participé'),
    ('a_participe',             'Mesure', 'Indicateur booléen de participation (0/1)'),
]

tbl4 = doc.add_table(rows=1 + len(fact_rows), cols=3)
tbl4.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, w in enumerate(fact_widths):
    for row in tbl4.rows:
        row.cells[i].width = w

header_row(tbl4, fact_cols, bg='C00000')
for ri, row_data in enumerate(fact_rows):
    row = tbl4.rows[ri+1]
    bg  = 'FFF2F2' if ri % 2 == 0 else 'FFFFFF'
    add_table_row(row, list(row_data), bold_first=True, bg=bg, center_from=3)

doc.add_paragraph()

# ── Dimensions ──────────────────────────────────────────────────────────────
p = doc.add_paragraph()
r = p.add_run('Tables de dimensions')
r.bold = True; r.font.size = Pt(11); r.font.color.rgb = RGBColor(0x1F,0x4E,0x79)

dimensions = [
    ('DIM_MEDECIN', 'App10, App3', [
        ('id_medecin (PK)', 'Identifiant unique'),
        ('nom, prenom',     'Identité du médecin'),
        ('specialite',      'Spécialité médicale'),
        ('adresse',         'Adresse du cabinet'),
        ('id_secteur (FK)', 'Rattachement au secteur'),
    ]),
    ('DIM_PRODUIT', 'App4', [
        ('id_produit (PK)',    'Identifiant unique'),
        ('nom_generique',      'Nom générique du médicament'),
        ('aire_therapeutique', 'Classe thérapeutique'),
        ('packaging',          'Taille du packaging'),
        ('formule',            'Formule chimique'),
        ('site_production',    'Site de fabrication'),
        ('modele',             'Vente ou échantillon'),
    ]),
    ('DIM_SECTEUR', 'App10', [
        ('id_secteur (PK)', 'Identifiant unique'),
        ('code_secteur',    'Code du secteur commercial'),
        ('libelle',         'Libellé du secteur'),
        ('region',          'Région géographique'),
    ]),
    ('DIM_TEMPS', 'Calculé', [
        ('id_temps (PK)', 'Identifiant unique'),
        ('date',          'Date complète'),
        ('mois',          'Mois (numérique)'),
        ('trimestre',     'Trimestre'),
        ('annee',         'Année (analyse sur 5 ans)'),
    ]),
    ('DIM_OPERATION_MARKETING', 'App5', [
        ('id_operation (PK)', 'Identifiant unique'),
        ('libelle',           'Intitulé de l\'opération'),
        ('type',              'Type (congrès, symposium…)'),
        ('lieu',              'Lieu de l\'opération'),
        ('date_operation',    'Date de l\'opération'),
        ('id_produit (FK)',   'Produit concerné par l\'opération'),
    ]),
]

dim_tbl_cols  = ['Attribut', 'Description']
dim_tbl_widths= [Cm(4.5), Cm(8)]

for dim_name, source, attrs in dimensions:
    p = doc.add_paragraph()
    r1 = p.add_run(dim_name)
    r1.bold = True; r1.font.size = Pt(10); r1.font.color.rgb = RGBColor(0x1F,0x4E,0x79)
    r2 = p.add_run(f'  (source : {source})')
    r2.font.size = Pt(9); r2.italic = True

    dtbl = doc.add_table(rows=1 + len(attrs), cols=2)
    dtbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, w in enumerate(dim_tbl_widths):
        for row in dtbl.rows:
            row.cells[i].width = w
    header_row(dtbl, dim_tbl_cols, bg='2E74B5')
    for ri, (attr, desc) in enumerate(attrs):
        row = dtbl.rows[ri+1]
        bg  = 'EBF3FB' if ri % 2 == 0 else 'FFFFFF'
        add_table_row(row, [attr, desc], bold_first=True, bg=bg, center_from=5)
    doc.add_paragraph()

# ── Justification ────────────────────────────────────────────────────────────
p = doc.add_paragraph()
r = p.add_run('Justification du modèle')
r.bold = True; r.font.size = Pt(11); r.font.color.rgb = RGBColor(0x1F,0x4E,0x79)

points = [
    'La table de faits centrale agrège les métriques quantitatives (ventes, participation) '
     'permettant la corrélation demandée par App6.',
    'Les dimensions Médecin, Produit, Secteur et Temps sont des dimensions conformes '
     'réutilisables pour d\'autres processus (visites, échantillons).',
    'La dimension Temps permet les analyses sur 5 années glissantes mentionnées dans App6.',
    'La dimension Opération Marketing permet de comparer les types d\'opérations '
     '(congrès vs symposium…) comme exigé par App6.',
    'Les sources de données sont toutes identifiées : App4, App5, App10 (référentiels) '
     'et données ventes externes intégrées via App7 (ETL).',
]
for pt in points:
    p = doc.add_paragraph(style='List Bullet')
    r = p.add_run(pt)
    r.font.size = Pt(9)

# ── Sauvegarde ───────────────────────────────────────────────────────────────
out = r'C:\Users\ryanv\OneDrive\Bureau\IPSA\Bachelor_3\systeme_aide_information\TP1_VEERAPEN_RYAN.docx'
doc.save(out)
print(f'Fichier créé : {out}')
