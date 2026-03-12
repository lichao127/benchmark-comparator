#!/usr/bin/env python3
"""
STIG Benchmark Comparison Tool
Compares two STIG benchmarks to identify:
1. Direct matches despite ID/terminology variations
2. Control mappings with confidence levels
3. Stricter/more lenient requirement changes
4. Removed controls
5. New controls
"""

import xml.etree.ElementTree as ET
from difflib import SequenceMatcher
from pathlib import Path
import json
import argparse
import sys
from typing import Dict, List, Tuple, Optional

class STIGComparator:
    def __init__(self, old_path: str, new_path: str, old_name: str = "Old Benchmark", new_name: str = "New Benchmark"):
        self.old_path = old_path
        self.new_path = new_path
        self.old_name = old_name
        self.new_name = new_name
        self.old_controls = {}
        self.new_controls = {}
        self.matches = []
        self.removed = []
        self.new = []
        
    def parse_benchmark(self, filepath: str) -> Dict:
        """Parse XCCDF benchmark XML and extract controls."""
        controls = {}
        
        try:
            tree = ET.parse(filepath)
            root = tree.getroot()
            
            # Define namespace
            ns = {'xccdf': 'http://checklists.nist.gov/xccdf/1.1'}
            
            # Extract all Groups (controls)
            for group in root.findall('.//xccdf:Group', ns):
                group_id = group.get('id')
                
                # Get the actual Rule within the Group
                rule = group.find('.//xccdf:Rule', ns)
                if rule is None:
                    continue
                    
                rule_id = rule.get('id')
                version = rule.find('.//xccdf:version', ns)
                title = rule.find('.//xccdf:title', ns)
                description = rule.find('.//xccdf:description', ns)
                
                if title is None:
                    continue
                
                # Extract severity and weight
                severity = rule.get('severity', 'unknown')
                weight = rule.get('weight', '10.0')
                
                controls[group_id] = {
                    'id': group_id,
                    'rule_id': rule_id,
                    'version': version.text if version is not None else '',
                    'title': title.text.strip() if title is not None else '',
                    'description': description.text.strip() if description is not None else '',
                    'severity': severity,
                    'weight': weight
                }
        
        except Exception as e:
            print(f"Error parsing {filepath}: {e}")
            
        return controls
    
    def similarity_score(self, text1: str, text2: str) -> float:
        """Calculate text similarity score (0.0 to 1.0)."""
        if not text1 or not text2:
            return 0.0
        return SequenceMatcher(None, text1.lower(), text2.lower()).ratio()
    
    def extract_key_terms(self, text: str) -> set:
        """Extract key terms from control title/description."""
        # Remove common words
        stop_words = {
            'must', 'should', 'may', 'will', 'be', 'have', 'the', 'a', 'an',
            'and', 'or', 'not', 'of', 'is', 'are', 'was', 'were', 'been',
            'to', 'for', 'on', 'in', 'at', 'by', 'with', 'from', 'if', 'ubuntu'
        }
        
        words = text.lower().split()
        return {w for w in words if len(w) > 3 and w not in stop_words}
    
    def find_best_match(self, old_control: Dict) -> Optional[Tuple[str, float]]:
        """Find best matching control in new benchmark based on semantic similarity."""
        best_match_id = None
        best_score = 0.6  # Minimum threshold
        
        old_title = old_control['title']
        old_terms = self.extract_key_terms(old_title)
        
        for new_id, new_control in self.new_controls.items():
            new_title = new_control['title']
            new_terms = self.extract_key_terms(new_title)
            
            # Calculate similarity metrics
            title_similarity = self.similarity_score(old_title, new_title)
            term_overlap = len(old_terms & new_terms) / max(len(old_terms | new_terms), 1)
            
            # Combined score (weighted)
            combined_score = (title_similarity * 0.6) + (term_overlap * 0.4)
            
            if combined_score > best_score:
                best_score = combined_score
                best_match_id = new_id
        
        if best_match_id:
            return (best_match_id, best_score)
        return None
    
    def assess_confidence(self, score: float) -> str:
        """Assess confidence level based on similarity score."""
        if score >= 0.85:
            return "High"
        elif score >= 0.70:
            return "Medium"
        else:
            return "Low"
    
    def detect_context_change(self, old_title: str, old_desc: str, 
                             new_title: str, new_desc: str) -> Optional[str]:
        """Detect if requirement has become stricter or more lenient."""
        old_full = (old_title + " " + old_desc).lower()
        new_full = (new_title + " " + new_desc).lower()
        
        # Keywords indicating stricter requirements
        stricter_keywords = {
            'must require', 'must be disabled', 'must be enabled', 
            'must not', 'cannot contain', 'restrict', 'deny',
            'disable', 'prohibit', 'mandatory', 'required'
        }
        
        # Keywords indicating more lenient requirements
        lenient_keywords = {
            'may', 'optional', 'consider', 'recommended', 'where applicable',
            'if applicable', 'should', 'encouraged'
        }
        
        old_strict_count = sum(1 for kw in stricter_keywords if kw in old_full)
        old_lenient_count = sum(1 for kw in lenient_keywords if kw in old_full)
        
        new_strict_count = sum(1 for kw in stricter_keywords if kw in new_full)
        new_lenient_count = sum(1 for kw in lenient_keywords if kw in new_full)
        
        if new_strict_count > old_strict_count:
            return "Stricter"
        elif new_lenient_count > old_lenient_count:
            return "More Lenient"
        elif new_full != old_full:
            return "Modified Requirements"
        else:
            return None
    
    def compare(self):
        """Perform the full comparison."""
        print("Parsing benchmarks...")
        self.old_controls = self.parse_benchmark(self.old_path)
        self.new_controls = self.parse_benchmark(self.new_path)
        
        print(f"Found {len(self.old_controls)} controls in {self.old_name}")
        print(f"Found {len(self.new_controls)} controls in {self.new_name}")
        print("\nPerforming contextual comparison...\n")
        
        # Track matched new control IDs
        matched_new_ids = set()
        
        # Compare old -> new
        for old_id, old_control in self.old_controls.items():
            match_result = self.find_best_match(old_control)
            
            if match_result:
                new_id, score = match_result
                matched_new_ids.add(new_id)
                confidence = self.assess_confidence(score)
                
                new_control = self.new_controls[new_id]
                
                context_change = self.detect_context_change(
                    old_control['title'], old_control['description'],
                    new_control['title'], new_control['description']
                )
                
                self.matches.append({
                    'old_id': old_id,
                    'new_id': new_id,
                    'old_version_id': old_control.get('version', ''),
                    'new_version_id': new_control.get('version', ''),
                    'old_control': old_control,
                    'new_control': new_control,
                    'confidence': confidence,
                    'score': score,
                    'context_change': context_change
                })
            else:
                # No match found
                self.removed.append({
                    'id': old_id,
                    'control': old_control
                })
        
        # Find new controls in new benchmark
        for new_id, new_control in self.new_controls.items():
            if new_id not in matched_new_ids:
                self.new.append({
                    'id': new_id,
                    'control': new_control
                })
    
    def generate_report(self) -> str:
        """Generate comprehensive comparison report."""
        report = []
        
        report.append("=" * 80)
        report.append("STIG BENCHMARK COMPARISON REPORT")
        report.append(f"{self.old_name} (Old/Baseline) vs {self.new_name} (New)")
        report.append("=" * 80)
        report.append("")
        
        # Summary statistics
        report.append("## SUMMARY STATISTICS")
        report.append("")
        report.append(f"Total {self.old_name} Controls: {len(self.old_controls)}")
        report.append(f"Total {self.new_name} Controls: {len(self.new_controls)}")
        report.append(f"Matches Found: {len(self.matches)}")
        report.append(f"Removed Controls: {len(self.removed)}")
        report.append(f"New Controls: {len(self.new)}")
        report.append("")
        
        # Confidence breakdown
        high_conf = sum(1 for m in self.matches if m['confidence'] == 'High')
        med_conf = sum(1 for m in self.matches if m['confidence'] == 'Medium')
        low_conf = sum(1 for m in self.matches if m['confidence'] == 'Low')
        
        report.append("### Confidence Level Breakdown")
        report.append(f"  High Confidence: {high_conf}")
        report.append(f"  Medium Confidence: {med_conf}")
        report.append(f"  Low Confidence: {low_conf}")
        report.append("")
        
        # Context changes
        stricter = sum(1 for m in self.matches if m['context_change'] == 'Stricter')
        lenient = sum(1 for m in self.matches if m['context_change'] == 'More Lenient')
        modified = sum(1 for m in self.matches if m['context_change'] == 'Modified Requirements')
        
        report.append("### Context Change Summary")
        report.append(f"  Stricter Requirements: {stricter}")
        report.append(f"  More Lenient Requirements: {lenient}")
        report.append(f"  Modified Requirements: {modified}")
        report.append("")
        report.append("")
        
        # Detailed matches
        report.append("=" * 80)
        report.append("## CONTROL MAPPINGS")
        report.append("=" * 80)
        report.append("")
        
        # Group by category (extract from title prefix)
        matches_by_category = {}
        for match in self.matches:
            title = match['old_control']['title']
            # Extract main functionality from title
            category = title.split() [0] if title else "Other"
            if category not in matches_by_category:
                matches_by_category[category] = []
            matches_by_category[category].append(match)
        
        # Output matches by category
        for category in sorted(matches_by_category.keys()):
            report.append(f"### {category.upper()}")
            report.append("")
            
            for match in matches_by_category[category]:
                report.append(f"**{match['old_id']} → {match['new_id']}**")
                report.append(f"- **Confidence:** {match['confidence']} ({match['score']:.2%})")
                report.append(f"- **Old Version ID:** {match['old_version_id']}")
                report.append(f"- **New Version ID:** {match['new_version_id']}")
                report.append(f"- **{self.old_name} Control:** {match['old_control']['title']}")
                report.append(f"- **{self.new_name} Control:** {match['new_control']['title']}")
                
                if match['context_change']:
                    report.append(f"- **Context Change:** {match['context_change']}")
                
                report.append("")
        
        # Removed controls
        if self.removed:
            report.append("")
            report.append("=" * 80)
            report.append(f"## REMOVED CONTROLS ({self.old_name.upper()} ONLY)")
            report.append("=" * 80)
            report.append("")
            
            for item in self.removed:
                report.append(f"**{item['id']} [REMOVED]**")
                report.append(f"- **Title:** {item['control']['title']}")
                report.append(f"- **Severity:** {item['control']['severity']}")
                report.append("")
        
        # New controls
        if self.new:
            report.append("")
            report.append("=" * 80)
            report.append(f"## NEW CONTROLS ({self.new_name.upper()} ONLY)")
            report.append("=" * 80)
            report.append("")
            
            for item in self.new:
                report.append(f"**{item['id']} [NEW]**")
                report.append(f"- **Title:** {item['control']['title']}")
                report.append(f"- **Severity:** {item['control']['severity']}")
                report.append("")
        
        return "\n".join(report)


def main():
    # Parse command-line arguments
    parser = argparse.ArgumentParser(
        description='Compare two STIG benchmark XML files and generate a comprehensive control mapping report.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  python3 compare.py --old benchmark/old_version.xml --new benchmark/new_version.xml
  python3 compare.py --old ./baseline.xml --new ./updated.xml -o results/
        '''
    )
    
    parser.add_argument(
        '--old', 
        required=True,
        type=str,
        help='Path to the older benchmark XML file (baseline for comparison)'
    )
    parser.add_argument(
        '--new',
        required=True,
        type=str,
        help='Path to the newer benchmark XML file (to compare against)'
    )
    parser.add_argument(
        '-o', '--output',
        default='results',
        type=str,
        help='Output directory for reports (default: results)'
    )
    
    args = parser.parse_args()
    
    # Validate files exist
    old_path = Path(args.old)
    new_path = Path(args.new)
    
    if not old_path.exists():
        print(f"Error: Old benchmark file not found: {args.old}", file=sys.stderr)
        sys.exit(1)
    
    if not new_path.exists():
        print(f"Error: New benchmark file not found: {args.new}", file=sys.stderr)
        sys.exit(1)
    
    # Create output directory
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print("=" * 80)
    print("STIG BENCHMARK COMPARISON TOOL")
    print("=" * 80)
    print(f"\nOld (baseline) benchmark: {old_path.name}")
    print(f"New benchmark: {new_path.name}")
    print(f"Output directory: {output_dir.absolute()}")
    print()
    
    # Run comparison with benchmark names
    old_name = old_path.stem.replace('_', ' ')
    new_name = new_path.stem.replace('_', ' ')
    comparator = STIGComparator(str(old_path), str(new_path), old_name, new_name)
    comparator.compare()
    
    # Generate and save report
    report = comparator.generate_report()
    
    report_path = output_dir / "benchmark_comparison_report.md"
    with open(report_path, 'w') as f:
        f.write(report)
    
    # Also save JSON format for programmatic access
    json_output = {
        'summary': {
            'old_total': len(comparator.old_controls),
            'new_total': len(comparator.new_controls),
            'matches': len(comparator.matches),
            'removed': len(comparator.removed),
            'new': len(comparator.new)
        },
        'matches': [
            {
                'old_id': m['old_id'],
                'new_id': m['new_id'],
                'old_version_id': m['old_version_id'],
                'new_version_id': m['new_version_id'],
                'confidence': m['confidence'],
                'score': m['score'],
                'context_change': m['context_change'],
                'old_title': m['old_control']['title'],
                'new_title': m['new_control']['title']
            }
            for m in comparator.matches
        ],
        'removed': [{'id': r['id'], 'title': r['control']['title']} for r in comparator.removed],
        'new': [{'id': n['id'], 'title': n['control']['title']} for n in comparator.new]
    }
    
    json_path = output_dir / "benchmark_comparison.json"
    with open(json_path, 'w') as f:
        json.dump(json_output, f, indent=2)
    
    print("\n" + "=" * 80)
    print("COMPARISON COMPLETE!")
    print("=" * 80)
    print(f"\nMarkdown Report: {report_path}")
    print(f"JSON Data: {json_path}")
    print("\nFirst 60 lines of report:")
    print("-" * 80)
    print("\n".join(report.split("\n")[:60]))


if __name__ == "__main__":
    main()
