# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-08-22

### Added
- Initial alpha release
- Core objects: Event, Episode, ObservationPeriod with semantic contracts
- Data objects: Episodes, Events, ObsPeriodPerEntity with validation
- Cleaners: EpisodesCleaner and EventsCleaner with transparent auditing
  - Per-row rejection tracking with reasons
  - Consolidation of same-date records
  - Full accounting reports (rejected, consolidated, kept)
- Filters: EpisodesFilter, EventsFilter, ObsPeriodFilter for subsetting
- Episode analysis:
  - Duration distributions with per-entity statistics
  - Coverage analysis: active/inactive days, gaps, activity over time
  - Stratification by descriptor columns
- Event analysis:
  - Volume: prevalence and count distributions
  - Timing: time to nth event, recency, inter-event gaps
  - Shape: burstiness, memory, density, center of mass
- Event co-occurrence analysis:
  - Presence: Fisher's exact test, prevalence ratio, 2×2 tables
  - Gap timing: nearest-neighbor gaps, permutation testing, KS test
  - Directionality: mean signed gaps, Wilcoxon signed-rank test
- Episode-event interaction: classification by temporal position
- CohortTimeline: validated container for aligned episodes, events, observation periods
- Visualization framework:
  - Stacked timeline plots with configurable colors/fonts
  - Episode duration histograms, KDE, violin plots
  - Event volume/timing/shape plots
  - Co-occurrence gap and directionality plots
  - YAML-based configuration for all visualizations
- Reproducibility:
  - All configuration via YAML (semantics, cleaning, analysis, visualization)
  - Full audit trails for cleaning decisions
  - Vignettes reproducing published workflows (10 chapters)
- Testing: Comprehensive test suite pinned to published results
- Documentation: Docstrings for all public classes, module READMEs

### Known Limitations
- Episode × Episode analyzers not yet implemented (planned v0.2)
- Bootstrap confidence intervals planned for v0.3
- Interactive visualization and descriptor-based filtering planned for future releases
- Async support not available

### Development
- Python 3.10, 3.11, 3.12 supported
- GitHub Actions CI testing on all supported versions
- Editable install with dev dependencies available
