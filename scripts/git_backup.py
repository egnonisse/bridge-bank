"""Backup hebdomadaire Bridge Bank : commit + push vers le dépôt privé GitHub.

Silencieux (stdout vide) si rien à sauvegarder ; sinon un court message récap.
Appelé par le cron Hermes via le wrapper bridgebank_backup.py.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(*args: str) -> str:
    return subprocess.run(
        list(args), cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace"
    ).stdout.strip()


def main() -> None:
    # GARDE-FOU (22/12/2026) : le 14/12 le backup a commité 69 fichiers sur la branche
    # de travail `codex/fiabilisation` (elle a été retrouvée avec ce commit en tête).
    # Cause : `git add -A` + `git commit` + `git push` sans branche explicite → tout se
    # fait sur la branche COURANTE. Une branche de travail ne doit JAMAIS recevoir de
    # commit « backup », et un backup ne doit jamais atterrir ailleurs que sur main.
    branche = run("git", "branch", "--show-current").strip()
    if branche != "main":
        print(
            f"⚠️ Backup Bridge Bank REPORTÉ : la branche courante est « {branche} », pas « main ».\n"
            f"   Le backup automatique ne commite QUE sur main (sinon il pollue une branche de travail).\n"
            f"   Revenir sur main avant le prochain passage (dimanche 09h)."
        )
        sys.exit(1)
    # B2-14 (13/10/2026) : `git add -A` embarquait AUSSI les livrables d'audit
    # (audit/) — des commits de backup « fourre-tout » rendaient l'historique
    # illisible (ex. 968998f : 25 fichiers mêlant audit + état + données). Les
    # livrables d'audit se committent EXPLICITEMENT dans leur lot (règle « un lot
    # = un commit », docs/architecture.md §9) ; le backup auto ne s'en occupe plus.
    # Le reste (src, scripts, tests, docs, data, fichiers racine) reste couvert.
    run("git", "add", "-A", "--", ".", ":(exclude)audit")
    staged = run("git", "diff", "--cached", "--name-only")
    if not staged:
        # Rien de nouveau : garder le silence (cron no_agent = pas de message)
        return
    count = len(staged.splitlines())
    run("git", "commit", "-m", f"chore: backup automatique — {count} fichier(s) modifié(s)")
    push = subprocess.run(
        # --no-verify DÉLIBÉRÉ : une sauvegarde ne doit JAMAIS être bloquée par un filet
        # rouge. Ce qu'on sauvegarde ici est un ÉTAT DE TRAVAIL ; le perdre serait pire que
        # de l'intégrer rouge, et la CI signalera le rouge dans la minute. Le crochet
        # `.githooks/pre-push` bloque, lui, les poussées manuelles.
        ["git", "push", "--no-verify", "origin", "main"], cwd=str(ROOT), capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    )
    if push.returncode != 0:
        print(f"⚠️ Backup Bridge Bank ÉCHOUÉ : {push.stderr.strip()[-300:]}")
        sys.exit(1)
    print(f"✓ Backup Bridge Bank : {count} fichier(s) commité(s) et poussé(s) sur GitHub")


if __name__ == "__main__":
    main()
