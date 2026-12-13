INDIVIDUAL = (20,19,18,17,16,15,15,14,14,13,13,12,12,11,11,10,10)
BONUS = (16,14,12,10)

def score_rows(rows):
    """Approved rows in chronological submission order, then ID order."""
    counts = [0]*4
    points, totals, groups = {}, {}, {}
    for row in rows:
        cat = row['category']
        batch = row['batch'] if cat == 3 else None
        if cat == 3 and not batch:
            raise ValueError('Bonus submissions must have a team batch')
        if batch and batch in groups:
            pts = groups[batch]
        else:
            rank = counts[cat]
            pts = BONUS[min(rank,3)] if cat == 3 else INDIVIDUAL[min(rank,16)]
            counts[cat] += 1
            if batch: groups[batch] = pts
        points[row['id']] = pts
        totals[row['person']] = totals.get(row['person'],0)+pts
    return points, totals
