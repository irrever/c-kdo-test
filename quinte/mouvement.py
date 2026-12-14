#!/usr/bin/env python3
"""Ancien suivi des mouvements de cotes : retiré. Aucune cote n'est lue dans le pipeline.

Ce script est conservé pour que la routine de bilan ne casse pas ; il ne fait rien d'autre qu'un message.
"""
import sys


def main(argv):
    print("mouvement : retiré (aucune cote n'est lue)%s." % (" pour %s" % argv[0] if argv else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
