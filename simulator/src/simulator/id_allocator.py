from dataclasses import replace


class TargetIdAllocator:
    def __init__(self, first_id):
        self._next_id = first_id

    def remap(self, rows):
        # Keep all events for one order together within this replay
        mapping = {}
        result = []
        for row in rows:
            key = (row.id_server, row.id_target)
            if key not in mapping:
                if self._next_id > 2147483647:
                    raise OverflowError("Target ID range exhausted")
                mapping[key] = self._next_id
                self._next_id += 1
            result.append(replace(row, id_target=mapping[key]))
        return result
