"""Load colour-science without its optional plotting dependency notice."""
import warnings

with warnings.catch_warnings():
    warnings.filterwarnings(
        "ignore",
        message=r'''"Matplotlib" related API features are not available: "No module named 'matplotlib'"''',
        module=r"^colour\.utilities\.verbose$",
    )
    import colour
