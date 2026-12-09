"""Provider boundary candidate. No live invocation."""
def version_matches(detail,plan,vid):
    return True
def preview_url(detail,role,side,vid):
    return detail['urls'][0]
