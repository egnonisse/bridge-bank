"""Contrôle des positions ouvertes puis veille expérimentale de clôture."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def propose_plafond(total: float) -> int:
    """Plafond de poche proposé : ~10 % du portefeuille, arrondi à 10 000 F."""
    if total <= 0:
        return 70_000
    return max(10_000, int(round(total * 0.10 / 10_000) * 10_000))


def check_open_spec_positions(api, notifier) -> None:
    """Filet des paris ouverts : délégué à src.speculation (source unique)."""
    from src.strategie.speculation import check_open_spec_positions as _impl

    _impl(api, notifier)


def main() -> None:
    from argparse import Namespace
    from src.collecte.bsapi import BSApi
    from src.main import cmd_specveille, get_notifier, load_config, load_dotenv

    load_dotenv()
    check_open_spec_positions(BSApi(), get_notifier(load_config()))
    cmd_specveille(Namespace())


if __name__ == "__main__":
    main()
