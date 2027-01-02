def shorten(text, limit):
    if len(text) <= limit:
        return text
    cut = text[:limit]
    return cut.rsplit(' ', 1)[0] if ' ' in cut else cut
