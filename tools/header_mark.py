"""The Greasy.wtf mark in every page's header. kit/paint.py calls this."""
import gc_mark


def stamp(im, s, header_y, ink):
    gc_mark.stamp(im, 64 * s, int((header_y - 100 / gc_mark.ASPECT / 2) * s), 100 * s, ink)
