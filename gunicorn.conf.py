# Lu automatiquement par gunicorn au demarrage (quelle que soit la commande
# de lancement configuree sur Render).
#
# Plusieurs fils d'execution dans l'unique processus : le tableau de bord
# interroge l'API toutes les 4 secondes, et avec un seul fil un clic dans le
# menu attendait derriere ces appels. Un seul processus reste obligatoire
# (thread de surveillance IMAP, limiteurs en memoire).
threads = 4
