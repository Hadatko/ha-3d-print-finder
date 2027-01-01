"""Constants for 3D Print Finder."""

from typing import Final

DOMAIN: Final = "ha_3d_print_finder"

# Site id -> hosts its model pages live on. The search service is a separate
# program, so links it returns are checked against this before the browser
# gets them; anything else (javascript:, another host) is dropped.
SITE_HOSTS: Final[dict[str, frozenset[str]]] = {
    "printables": frozenset({"printables.com", "www.printables.com"}),
    "makerworld": frozenset({"makerworld.com", "www.makerworld.com"}),
    "thingiverse": frozenset({"thingiverse.com", "www.thingiverse.com"}),
}

# Results per site, not per page: three sites give up to 36 cards.
RESULTS_PER_SITE: Final = 12

MAX_QUERY_LENGTH: Final = 200
# Cursors hold one short offset per site. This only stops absurd input.
MAX_CURSOR_LENGTH: Final = 2000
