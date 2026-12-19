"""EVE Online Battle Analyzer & Fit Generator."""
from .models import Battle, Killmail, Fit, AnalysisResult, Ship
from .analyzer import BattleAnalyzer
from .fits import FitGenerator
from .fetcher import ZKillboardFetcher, ESIFetcher, FileLoader, load_demo_battle
from .report import text_report, format_isk
from .data import SHIPS, PVP_FITS, PVE_FITS

__version__ = "1.0.3"
__all__ = ["Battle", "Killmail", "Fit", "AnalysisResult", "Ship",
           "BattleAnalyzer", "FitGenerator", "ZKillboardFetcher", "ESIFetcher",
           "FileLoader", "load_demo_battle", "text_report", "format_isk",
           "SHIPS", "PVP_FITS", "PVE_FITS"]
