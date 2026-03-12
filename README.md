# STIG Benchmark Comparison Tool

A Python-based tool for comparing two STIG (Security Technical Implementation Guide) benchmarks in XML format. This tool identifies control mappings, requirement changes, and differences between benchmark versions.

## Features

- **Semantic Control Matching**: Uses text similarity and term overlap to match controls across benchmarks despite ID/nomenclature variations
- **Confidence Scoring**: Assigns High/Medium/Low confidence levels to control mappings based on similarity metrics
- **Context Change Detection**: Identifies if requirements have become stricter, more lenient, or modified
- **Comprehensive Reporting**: Generates both human-readable Markdown and machine-processable JSON outputs
- **Flexible Input**: Works with any two STIG benchmarks—not limited to specific OS versions or vendors

## Installation

### Requirements
- Python 3.7+
- Standard library only (xml, difflib, pathlib, json, argparse)

### Setup
```bash
git clone <repository>
cd compliance-mapper
```

## Usage

### Basic Command
```bash
python3 compare.py --old <old_benchmark.xml> --new <new_benchmark.xml>
```

### Options
- `--old PATH` (required): Path to the baseline/older benchmark XML file
- `--new PATH` (required): Path to the comparison/newer benchmark XML file
- `-o, --output DIR` (optional): Output directory (default: `results/`)

### Examples

Compare Ubuntu STIG versions:
```bash
python3 compare.py \
  --old benchmark/U_CAN_Ubuntu_22-04_LTS_STIG_V2R7_Manual-xccdf.xml \
  --new benchmark/U_CAN_Ubuntu_24-04_LTS_STIG_V1R4_Manual-xccdf.xml \
  -o results/
```

Compare Red Hat versions:
```bash
python3 compare.py \
  --old rhel8.xml \
  --new rhel9.xml \
  -o rhel_comparison/
```

## Output

The tool generates two files in the output directory:

### 1. `benchmark_comparison_report.md`
Human-readable Markdown report containing:
- **Summary Statistics**: Total controls, matches found, removed/new controls
- **Confidence Breakdown**: Distribution of High/Medium/Low confidence matches
- **Context Change Summary**: Count of stricter, more lenient, and modified requirements
- **Control Mappings**: Detailed control-by-control comparison with:
  - Control IDs (old → new)
  - Version IDs (XCCDF version tags)
  - Confidence level and similarity score
  - Example: `UBTU-22-212015` → `UBTU-24-212015`
  - Control titles from both benchmarks
  - Context change indicators
- **Removed Controls**: Controls in old benchmark with no match in new
- **New Controls**: Controls in new benchmark with no match in old

### 2. `benchmark_comparison.json`
Structured JSON data for programmatic processing:
```json
{
  "summary": {
    "old_total": 3331,
    "new_total": 3264,
    "matches": 3200,
    "removed": 131,
    "new": 64
  },
  "matches": [
    {
      "old_id": "V-260469",
      "new_id": "V-270645",
      "old_version_id": "UBTU-22-212015",
      "new_version_id": "UBTU-24-212015",
      "confidence": "High",
      "score": 0.87,
      "context_change": "Stricter",
      "old_title": "...",
      "new_title": "..."
    }
  ],
  "removed": [{"id": "V-260000", "title": "..."}],
  "new": [{"id": "V-280000", "title": "..."}]
}
```

## How It Works

### Matching Algorithm
1. **Title Similarity** (60% weight): Uses `difflib.SequenceMatcher` to compare control titles character-by-character
2. **Term Overlap** (40% weight): Extracts meaningful keywords (filtered stop words) and calculates set intersection
3. **Combined Score**: `(title_similarity × 0.6) + (term_overlap × 0.4)`
4. **Threshold**: Controls must score ≥ 0.6 to be considered a match

### Confidence Levels
- **High**: Similarity score ≥ 0.85
- **Medium**: Similarity score ≥ 0.70
- **Low**: Similarity score < 0.70

### Context Change Detection
Analyzes keyword frequency shifts between old and new control descriptions to identify:
- **Stricter**: More mandatory/restrictive language
- **More Lenient**: More optional/advisory language
- **Modified Requirements**: Substantive changes in requirement text

## Benchmark Sources

STIG benchmarks are sourced from the Defense Information Systems Agency (DISA):

**Official STIG Repository**: https://www.cyber.mil/stigs/downloads/

Example files in this repository:
- `U_CAN_Ubuntu_22-04_LTS_STIG_V2R7_Manual-xccdf.xml` - Ubuntu 22.04 LTS v2 Release 7
- `U_CAN_Ubuntu_24-04_LTS_STIG_V1R4_Manual-xccdf.xml` - Ubuntu 24.04 LTS v1 Release 4

## Limitations

- Matching is heuristic-based; manual review of Low confidence matches is recommended
- Tool assumes valid XCCDF XML format with standard `http://checklists.nist.gov/xccdf/1.1` namespace
- Very similar requirement text may produce false negatives if control IDs change significantly
- Performance scales linearly with control count (no issues for ~3000 control benchmarks)

## Future Enhancements

- CSV/YAML output formats
- Batch comparison (multiple benchmark pairs)
- Confidence threshold configuration
- Control filtering by severity/category
- HTML report generation
- Interactive diff visualization

## Contact & Issues

For questions or improvements, please open an issue in the repository.

---

