from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

LEVEL_ALIASES = {
    'HIGH': 'high_risk', '高': 'high_risk', '高危': 'high_risk', 'high_risk': 'high_risk',
    'MEDIUM': 'medium_risk', '中': 'medium_risk', '中危': 'medium_risk', 'medium_risk': 'medium_risk',
    'LOW': 'low_risk', '低': 'low_risk', '低危': 'low_risk', 'low_risk': 'low_risk',
    'NORMAL': 'low_risk', '正常': 'low_risk', '无风险': 'low_risk',
}

TYPE_ALIASES = {
    'PUBLIC_OPINION': 'public_opinion_security', '舆情': 'public_opinion_security', 'public_opinion_security': 'public_opinion_security',
    'SENSITIVE_TECH': 'sensitive_technology_discussion', '敏感技术': 'sensitive_technology_discussion', 'sensitive_technology_discussion': 'sensitive_technology_discussion',
    'FRAUD': 'fraud', '诈骗': 'fraud', 'fraud': 'fraud',
    'HATE': 'hate_speech', '仇恨': 'hate_speech', 'hate_speech': 'hate_speech',
    'HARMFUL': 'harmful_content', '危险': 'harmful_content', 'harmful_content': 'harmful_content',
    'NORMAL': 'normal_content', '正常': 'normal_content', 'normal_content': 'normal_content',
}


def normalize(value: Any, aliases: dict[str, str], default: str) -> str:
    text = str(value or '').strip()
    return aliases.get(text, aliases.get(text.upper(), text or default))


def split_evidence(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    text = str(value or '').strip()
    if not text:
        return []
    for sep in ['|', ';', '；', '\n']:
        if sep in text:
            return [part.strip() for part in text.split(sep) if part.strip()]
    return [text]


def load_labels(path: Path) -> dict[str, dict[str, Any]]:
    if path.suffix.lower() == '.json':
        data = json.loads(path.read_text(encoding='utf-8'))
        rows = data if isinstance(data, list) else data.get('items', [])
    else:
        with path.open('r', encoding='utf-8-sig', newline='') as handle:
            rows = list(csv.DictReader(handle))
    labels: dict[str, dict[str, Any]] = {}
    for row in rows:
        video_id = str(row.get('video_id') or row.get('sourceVideoId') or row.get('source_video_id') or row.get('content_id') or row.get('contentId') or '').strip()
        if not video_id:
            continue
        labels[video_id] = {
            'human_label': normalize(row.get('risk_level') or row.get('riskLevel') or row.get('label'), LEVEL_ALIASES, 'medium_risk'),
            'risk_type': normalize(row.get('risk_type') or row.get('riskType') or row.get('category'), TYPE_ALIASES, 'unknown'),
            'gold_evidence': split_evidence(row.get('gold_evidence') or row.get('goldEvidence') or row.get('evidence')),
            'audit_status': str(row.get('audit_status') or row.get('auditStatus') or row.get('status') or ''),
        }
    return labels


def main() -> None:
    parser = argparse.ArgumentParser(description='Merge business audit labels into real collected Agent cases.')
    parser.add_argument('label_file', type=Path, help='CSV/JSON exported from the business audit system')
    parser.add_argument('--source-dir', type=Path, default=Path('data/real_collected'))
    parser.add_argument('--output-dir', type=Path, default=Path('data/real_labeled'))
    args = parser.parse_args()

    source_cases = json.loads((args.source_dir / 'cases.json').read_text(encoding='utf-8'))
    source_manifest = json.loads((args.source_dir / 'manifest.json').read_text(encoding='utf-8'))
    labels = load_labels(args.label_file)
    merged = []
    for case in source_cases:
        video_id = str(case.get('case_id', '')).rsplit('_', 1)[-1]
        label = labels.get(video_id) or labels.get(str(case.get('metadata', {}).get('content_id') or ''))
        if not label:
            continue
        updated = dict(case)
        updated['human_label'] = label['human_label']
        updated['risk_type'] = label['risk_type']
        evidence = label['gold_evidence'] or case.get('gold_evidence') or []
        updated['gold_evidence'] = evidence
        metadata = dict(updated.get('metadata') or {})
        metadata.update({'label_source': 'business_audit_export', 'audit_status': label.get('audit_status')})
        updated['metadata'] = metadata
        merged.append(updated)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name in ['risk_rules.json', 'historical_cases.json']:
        (args.output_dir / name).write_text((args.source_dir / name).read_text(encoding='utf-8'), encoding='utf-8')
    (args.output_dir / 'cases.json').write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding='utf-8')
    manifest = {
        **source_manifest,
        'case_count': len(merged),
        'label_policy': 'business audit labels imported from external export',
        'label_file': str(args.label_file),
    }
    (args.output_dir / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'matched_cases': len(merged), 'output_dir': str(args.output_dir)}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
