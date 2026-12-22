"""CLI de sauvegarde Bridge Bank — délègue au cœur `scripts/sauvegarde_etat.py` (LOT 01, 22/12/2026).

ANCIEN COMPORTEMENT (supprimé) : `git add -A` + `git commit` + `git push` sur la branche COURANTE
→ incident du 20/12 (69 fichiers commités sur `codex/fiabilisation`).

NOUVEAU : snapshot immuable poussé vers `refs/heads/sauvegarde/etat-travail` (voir sauvegarde_etat.py).

Usage :
    python scripts/git_backup.py                        # sauvegarde (silencieuse si rien à faire)
    python scripts/git_backup.py --verifier-destination  # affiche ref + dossier, n'écrit rien
    python scripts/git_backup.py --verifier-restauration # restaure le dernier bundle et compare
    python scripts/git_backup.py --forcer-verrou          # supprime un verrou sciemment
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sauvegarde_etat as se  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Sauvegarde d'état Bridge Bank (snapshot sans ref)")
    ap.add_argument("--verifier-destination", action="store_true")
    ap.add_argument("--verifier-restauration", action="store_true")
    ap.add_argument("--forcer-verrou", action="store_true")
    args = ap.parse_args()
    try:
        if args.verifier_destination:
            ref, dossier = se.valider_destination()
            print(f"ref={ref}\ndossier={dossier}")
            return 0
        if args.verifier_restauration:
            return se.verifier_restauration()
        return se.sauvegarder(forcer_verrou=args.forcer_verrou)
    except se.Arret as e:
        print(f"✗ Backup Bridge Bank : {e.message}", file=sys.stderr)
        return e.code


if __name__ == "__main__":
    raise SystemExit(main())
