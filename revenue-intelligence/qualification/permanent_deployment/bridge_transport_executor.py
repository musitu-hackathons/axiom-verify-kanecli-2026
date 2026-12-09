"""Scoped provider transport contract, not live activation."""
class Provider:
    def __init__(self,account,token,side,role,opener):
        self.opener=opener
    def call(self,kind,*,vid=None,page=None,plan=None):
        return self.opener(None,timeout=20)
