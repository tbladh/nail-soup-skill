"""Catch checkout-name assumptions without renaming stable component contracts."""
from pathlib import Path
import re
import unittest

RECIPE=Path(__file__).resolve().parents[1]/'template/skill/recipe'


class SiteIndependence(unittest.TestCase):
    def test_deployment_links_exist_in_the_distributed_recipe(self):
        deployment=RECIPE/'DEPLOYMENT.md'
        if not deployment.is_file():self.skipTest('Run against the materialized product recipe')
        for target in re.findall(r'\]\(([^)#]+)(?:#[^)]*)?\)',deployment.read_text(encoding='utf-8')):
            if '://' not in target:
                self.assertTrue((RECIPE/target).is_file(),target)

    def test_recipe_does_not_require_a_fixed_checkout_name(self):
        patterns=[r'~/nail-soup(?:/|\b)',r'''Path\.home\(\)\s*/\s*['"]nail-soup(?:/|['"])''',
                  r'''lookup\([^\n]*HOME[^\n]*?/nail-soup/''']
        findings=[]
        for path in RECIPE.rglob('*'):
            if not path.is_file() or path.suffix not in ('.md','.py','.yml','.j2','.json','.sh','.ps1'):continue
            text=path.read_text(encoding='utf-8-sig')
            if any(re.search(pattern,text) for pattern in patterns):findings.append(str(path.relative_to(RECIPE)))
            if path.suffix=='.md' and re.search(r'nail-soup (?:checkout|repository|controller)',text,re.I):findings.append(str(path.relative_to(RECIPE)))
        self.assertEqual(findings,[],'Resolve paths from the actual checkout or explicit operator inputs')
