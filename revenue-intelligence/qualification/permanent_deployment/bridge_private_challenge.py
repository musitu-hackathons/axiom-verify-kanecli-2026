"""Private in-process challenge custody, never a production activation."""
class Challenge:
    def __init__(self,role,not_before,expires):
        pass
    def public_scope(self):
        return {}
    def probe(self,edge,arms,clock,transport=None):
        return None
