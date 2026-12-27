"""
episodes_cleaner.py
EpisodesCleaner — transparent, auditable cleaning of raw episode data.
Produces a validated Episodes object with a full quality report.
"""
from __future__ import annotations
import pandas as pd

from .configs.episodes_cleaner_config import EpisodesCleanerConfig
from eventus.semantics.episode_semantics import EpisodeSemantics

_ERROR_PREFIX = "[EpisodesCleaner] Error"

# Rejection / action reasons
_REASON_NULL_ENTITY        = "null_entity_id"
_REASON_NULL_START         = "null_start_date"
_REASON_NULL_END           = "null_end_date"
_REASON_PARSE_START        = "unparseable_start_date"
_REASON_PARSE_END          = "unparseable_end_date"
_REASON_BEFORE_FLOOR       = "before_date_floor"
_REASON_AFTER_CEILING      = "after_date_ceiling"
_REASON_CAUSALITY_REJECTED = "end_before_start_rejected"
_REASON_CAUSALITY_SWAPPED  = "end_before_start_swapped"
_REASON_COALESCED_START    = "start_coalesced_from_end"
_REASON_COALESCED_END      = "end_coalesced_from_start"
_REASON_DUPLICATE          = "duplicate_row"


class EpisodesCleaner:
    """
    'I am a transparent, auditable pipeline that cleans raw episode data and records every decision I make.'

    Applies configurable cleaning rules to a raw DataFrame and produces
    a validated Episodes object. Every rejected or modified row is recorded
    with an explicit reason. Call quality_report() to see a full summary
    of what happened and why.

    Parameters
    ----------
    data : pd.DataFrame
        Raw input DataFrame — may be messy.
    semantics : EpisodeSemantics
        Column mapping for entity_id, start_time, end_time.
    config : EpisodesCleanerConfig | None
        Cleaning rules. Defaults to EpisodesCleanerConfig() if not provided.

    Examples
    --------
    >>> cleaner = EpisodesCleaner(raw_df, sem)
    >>> episodes  = cleaner.clean()
    >>> cleaner.quality_report()

    >>> config  = EpisodesCleanerConfig.build_from_yaml("cleaner.yaml")
    >>> cleaner = EpisodesCleaner(raw_df, sem, config)
    >>> episodes  = cleaner.clean()
    """

    # ── Attributes ───────────────────────────────────────────────────────
    _raw:       pd.DataFrame          # original input, never mutated
    _semantics: EpisodeSemantics      # column mappings and identity
    _config:    EpisodesCleanerConfig # cleaning rules
    _cleaned:   pd.DataFrame | None  # set after .clean() is called
    _rejected:  pd.DataFrame | None  # rows removed, with reason column
    _modified:  pd.DataFrame | None  # rows kept but changed, with reason
    _n_input:   int                  # row count of original input

    def __init__(
        self,
        data:      pd.DataFrame,
        semantics: EpisodeSemantics,
        config:    EpisodesCleanerConfig | None = None,
    ) -> None:
        if not isinstance(semantics, EpisodeSemantics):
            raise TypeError(
                f"{_ERROR_PREFIX}: semantics must be an EpisodeSemantics object, "
                f"got {type(semantics).__name__}"
            )
        if config is None:
            config = EpisodesCleanerConfig()
        if not isinstance(config, EpisodesCleanerConfig):
            raise TypeError(
                f"{_ERROR_PREFIX}: config must be an EpisodesCleanerConfig object, "
                f"got {type(config).__name__}"
            )

        self._raw       = data.copy()
        self._semantics = semantics
        self._config    = config
        self._cleaned   = None
        self._rejected  = None
        self._modified  = None
        self._n_input   = len(data)

        # Validate MergeConfig against semantics
        if config.merge is not None:
            config.merge.validate_against_semantics(
                also_defined_by = semantics.also_defined_by or [],
                descriptor_cols = semantics.descriptor_cols or {},
            )

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #

    def clean(self) -> "Episodes":
        """
        Apply cleaning rules and return a validated Episodes object.

        Pipeline order:
        1.  Parse dates             (if config.parse_dates)
        2.  Normalize to date only  (if config.normalize_dates)
        3.  Reject null entity IDs
        4.  Coalesce missing dates  (if config.coalesce_dates)
            or reject null start/end
        5.  Reject rows outside date_floor / date_ceiling
        6.  Causality check         (reject or swap end < start)
        7.  Drop exact duplicates   (if config.drop_duplicates)
        8.  Merge overlapping       (if config.merge is not None)

        Returns
        -------
        Episodes
            A validated Episodes object containing only clean rows.
        """
        from eventus.data_objects.episodes import Episodes
        from eventus.cleaners.merge_utils import merge_overlapping_episodes

        df  = self._raw.copy()
        ec  = self._semantics.entity_id_col
        sc  = self._semantics.start_time_col
        en  = self._semantics.end_time_col
        cfg = self._config

        rejected_frames = []
        modified_frames = []

        # ── 1. Parse dates ────────────────────────────────────────────────
        if cfg.parse_dates:
            for col, reason in [(sc, _REASON_PARSE_START), (en, _REASON_PARSE_END)]:
                if col in df.columns:
                    parsed = pd.to_datetime(df[col], errors="coerce")
                    bad    = df[parsed.isna() & df[col].notna()].copy()
                    if len(bad) > 0:
                        bad["_rejection_reason"] = reason
                        rejected_frames.append(bad)
                        df = df[~(parsed.isna() & df[col].notna())].copy()
                    df[col] = pd.to_datetime(df[col], errors="coerce")
        else:
            for col in [sc, en]:
                if col in df.columns:
                    df[col] = pd.to_datetime(df[col], errors="coerce")

        # ── 2. Normalize to date only ─────────────────────────────────────
        if cfg.normalize_dates:
            for col in [sc, en]:
                if col in df.columns:
                    df[col] = df[col].dt.normalize()

        # ── 3. Null entity ID ─────────────────────────────────────────────
        mask = df[ec].isna()
        if mask.any():
            bad = df[mask].copy()
            bad["_rejection_reason"] = _REASON_NULL_ENTITY
            rejected_frames.append(bad)
            df = df[~mask].copy()

        # ── 4. Coalesce or reject null start/end ──────────────────────────
        if cfg.coalesce_dates:
            # Coalesce start from end
            missing_start = df[sc].isna() & df[en].notna()
            if missing_start.any():
                modified = df[missing_start].copy()
                df.loc[missing_start, sc] = df.loc[missing_start, en]
                modified["_rejection_reason"] = _REASON_COALESCED_START
                modified_frames.append(modified)

            # Coalesce end from start
            missing_end = df[en].isna() & df[sc].notna()
            if missing_end.any():
                modified = df[missing_end].copy()
                df.loc[missing_end, en] = df.loc[missing_end, sc]
                modified["_rejection_reason"] = _REASON_COALESCED_END
                modified_frames.append(modified)

            # Still reject if both are null
            for col, reason in [(sc, _REASON_NULL_START), (en, _REASON_NULL_END)]:
                mask = df[col].isna()
                if mask.any():
                    bad = df[mask].copy()
                    bad["_rejection_reason"] = reason
                    rejected_frames.append(bad)
                    df = df[~mask].copy()
        else:
            # Reject any null start or end
            for col, reason in [(sc, _REASON_NULL_START), (en, _REASON_NULL_END)]:
                mask = df[col].isna()
                if mask.any():
                    bad = df[mask].copy()
                    bad["_rejection_reason"] = reason
                    rejected_frames.append(bad)
                    df = df[~mask].copy()

        # ── 5. Date floor / ceiling ───────────────────────────────────────
        floor   = pd.Timestamp(cfg.date_floor)
        ceiling = pd.Timestamp(cfg.date_ceiling)

        mask = df[sc] < floor
        if mask.any():
            bad = df[mask].copy()
            bad["_rejection_reason"] = _REASON_BEFORE_FLOOR
            rejected_frames.append(bad)
            df = df[~mask].copy()

        mask = df[en] > ceiling
        if mask.any():
            bad = df[mask].copy()
            bad["_rejection_reason"] = _REASON_AFTER_CEILING
            rejected_frames.append(bad)
            df = df[~mask].copy()

        # ── 6. Causality check ────────────────────────────────────────────
        bad_causality = df[en] < df[sc]
        if bad_causality.any():
            if cfg.causality_check == "swap":
                # Step 5 ran before the swap, so recheck the limits here
                too_early = bad_causality & (df[en] < floor)
                too_late  = bad_causality & ~too_early & (df[sc] > ceiling)
                for mask, reason in [
                    (too_early, _REASON_BEFORE_FLOOR),
                    (too_late,  _REASON_AFTER_CEILING),
                ]:
                    if mask.any():
                        bad = df[mask].copy()
                        bad["_rejection_reason"] = reason
                        rejected_frames.append(bad)
                in_range      = ~(too_early | too_late)
                df            = df[in_range].copy()
                bad_causality = bad_causality[in_range]

                modified = df[bad_causality].copy()
                modified["_rejection_reason"] = _REASON_CAUSALITY_SWAPPED
                modified_frames.append(modified)
                # Swap start and end
                df.loc[bad_causality, [sc, en]] = (
                    df.loc[bad_causality, [en, sc]].values
                )
            else:  # reject
                bad = df[bad_causality].copy()
                bad["_rejection_reason"] = _REASON_CAUSALITY_REJECTED
                rejected_frames.append(bad)
                df = df[~bad_causality].copy()

        # ── 7. Drop duplicate rows ────────────────────────────────────────
        if cfg.drop_duplicate_rows:
            dupes = df.duplicated(keep="first")
            if dupes.any():
                bad = df[dupes].copy()
                bad["_rejection_reason"] = _REASON_DUPLICATE
                rejected_frames.append(bad)
                df = df[~dupes].copy()

        # ── Combine rejected and modified ─────────────────────────────────
        self._rejected = (
            pd.concat(rejected_frames, ignore_index=True)
            if rejected_frames
            else pd.DataFrame(columns=list(df.columns) + ["_rejection_reason"])
        )
        self._modified = (
            pd.concat(modified_frames, ignore_index=True)
            if modified_frames
            else pd.DataFrame(columns=list(df.columns) + ["_rejection_reason"])
        )

        self._cleaned = df.reset_index(drop=True)

        # Rows that survived rejection, before any merge folds some together.
        self._n_surviving_before_merge = len(self._cleaned)

        # ── 8. Merge overlapping ──────────────────────────────────────────
        if cfg.merge is not None and len(self._cleaned) > 0:
            self._cleaned = merge_overlapping_episodes(
                self._cleaned, self._semantics, cfg.merge
            )

        return Episodes(self._cleaned, self._semantics)

    def calc_report(self) -> dict:  
        """Return a structured summary of the cleaning results as a dictionary."""  
        self._require_cleaned("quality_report_dict")  
    
        n_clean    = len(self._cleaned)  
        n_rejected = len(self._rejected)  
        n_modified = len(self._modified)  
        n_total    = self._n_input  
        # Rows folded into surviving episodes by interval merging. These were
        # NOT rejected — they were combined into another row. Reconciliation:
        #   total_input = rejected + merged_away + clean
        n_surviving = getattr(self, "_n_surviving_before_merge", n_clean)
        n_merged_away = n_surviving - n_clean

        report = {  
            "total_input_rows": n_total,  
            "rejected": [],  
            "modified": [],  
            "totals": {  
                "total_rejected": {  
                    "count": n_rejected,  
                    "pct_of_input": round(100 * n_rejected / n_total, 1)  
                },  
                "total_modified_kept": {  
                    "count": n_modified,  
                    "pct_of_input": round(100 * n_modified / n_total, 1)  
                } if n_modified > 0 else None,  
                "merged_away": {  
                    "count": n_merged_away,  
                    "pct_of_input": round(100 * n_merged_away / n_total, 1)  
                } if n_merged_away > 0 else None,  
                "clean_rows": {  
                    "count": n_clean,  
                    "pct_of_input": round(100 * n_clean / n_total, 1)  
                }  
            }  
        }  
    
        # Rejected breakdown  
        if n_rejected > 0:  
            counts = (  
                self._rejected["_rejection_reason"]  
                .value_counts()  
                .reset_index()  
            )  
            counts.columns = ["reason", "n"]  
            for _, row in counts.iterrows():  
                report["rejected"].append({  
                    "reason": row["reason"],  
                    "count": int(row["n"]),  
                    "pct_of_input": round(100 * row["n"] / n_total, 1)  
                })  
    
        # Modified breakdown  
        if n_modified > 0:  
            counts = (  
                self._modified["_rejection_reason"]  
                .value_counts()  
                .reset_index()  
            )  
            counts.columns = ["reason", "n"]  
            for _, row in counts.iterrows():  
                report["modified"].append({  
                    "reason": row["reason"],  
                    "count": int(row["n"]),  
                    "pct_of_input": round(100 * row["n"] / n_total, 1)  
                })  
    
        # Optional merge info
        if self._config.merge is not None:
            report["merge_info"] = {
                "meaningful_gap_days":    self._config.merge.meaningful_gap_days,
                "clean_rows_after_merge": n_clean,
            }
    
        return report  
    
    def print_report(self) -> None:  
        """Pretty-print the quality report dictionary."""  
        report = self.calc_report()
        print("Cleaning report")  
        print("─" * 56)  
        print(f"{'Total input rows:':<42} {report['total_input_rows']:>8,}")  
        print("─" * 56)  
    
        # Rejected section  
        rejected = report.get("rejected", [])  
        if rejected:  
            print("  Rejected:")  
            for item in rejected:  
                label = f"    {item['reason']}:"  
                print(f"{label:<44} {item['count']:>6,}   ({item['pct_of_input']}%)")  
        else:  
            print("  No rows rejected")  
    
        # Modified section  
        modified = report.get("modified", [])  
        if modified:  
            print("  Modified (kept):")  
            for item in modified:  
                label = f"    {item['reason']}:"  
                print(f"{label:<44} {item['count']:>6,}   ({item['pct_of_input']}%)")  
    
        print("─" * 56)  
    
        # Totals section  
        totals = report.get("totals", {})  
        if "total_rejected" in totals and totals["total_rejected"]:  
            tr = totals["total_rejected"]  
            print(f"{'Total rejected:':<42} {tr['count']:>8,}   ({tr['pct_of_input']}%)")  
    
        if "total_modified_kept" in totals and totals["total_modified_kept"]:  
            tm = totals["total_modified_kept"]  
            print(f"{'Total modified (kept):':<42} {tm['count']:>8,}   ({tm['pct_of_input']}%)")  
    
        if totals.get("merged_away"):  
            ma = totals["merged_away"]  
            print(f"{'Merged into other episodes:':<42} {ma['count']:>8,}   ({ma['pct_of_input']}%)")  
    
        if "clean_rows" in totals:  
            cr = totals["clean_rows"]  
            print(f"{'Clean rows:':<42} {cr['count']:>8,}   ({cr['pct_of_input']}%)")  

    # ------------------------------------------------------------------ #
    # Properties
    # ------------------------------------------------------------------ #

    @property
    def rejected(self) -> pd.DataFrame:
        """Rows that were removed, with _rejection_reason column."""
        self._require_cleaned("rejected")
        return self._rejected.copy()

    @property
    def modified(self) -> pd.DataFrame:
        """Rows that were kept but modified (coalesced or swapped),
        with _rejection_reason describing what changed."""
        self._require_cleaned("modified")
        return self._modified.copy()



    # ------------------------------------------------------------------ #
    # Internal helpers
    # ------------------------------------------------------------------ #

    def _require_cleaned(self, method_name: str) -> None:
        if self._cleaned is None:
            raise ValueError(
                f"{_ERROR_PREFIX}: .{method_name}() requires calling .clean() first."
            )

    def __repr__(self) -> str:
        status = "cleaned" if self._cleaned is not None else "not yet cleaned"
        return (
            f"EpisodesCleaner(\n"
            f"  input rows : {self._n_input:,}\n"
            f"  status     : {status}\n"
            f"  config     : {self._config.__class__.__name__}\n"
            f")"
        )
