"""Reglages de la detection d'accidents (un seul endroit pour les modifier).

Destination : ml/accident/settings.py
"""

# Un accident n'est signale (et enregistre en base) que si la probabilite du
# classifieur atteint ce seuil. 0.98 car place_mohammed_v (congestion, sans
# accident) atteignait 0.90 de proba max, et casa_port (accident) 1.0.
ACCIDENT_CONF = 0.98

# Ecart sous le seuil a partir duquel une video "sans accident" est marquee
# "a verifier" (proba max proche du seuil, le modele hesite).
NEAR_MISS_MARGIN = 0.1

# Densite : mediane de vehicules par image au-dela de laquelle le trafic est
# dit dense (casa_port = 4, maarif = 5, place_mohammed_v = 12).
# Information affichee a part : ce n'est pas le verdict.
DENSE_MEDIAN = 8

# Seuil de confiance de YOLOv8n pour compter les vehicules.
# A garder identique dans training/extract_density_series.py (variable CONF).
VEHICLE_CONF = 0.3