from .decontamination import decontaminate_edges
from .alpha import refine_alpha
from .spill import apply_edge_spill
from .shadow import generate_contact_shadow


def refine_foreground(rgb, alpha, background):
    rgb = decontaminate_edges(rgb, alpha)

    alpha = refine_alpha(alpha)

    rgb = apply_edge_spill(rgb, alpha, background)

    shadow = generate_contact_shadow(alpha)

    return rgb, alpha, shadow
