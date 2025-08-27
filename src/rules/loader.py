import json
from pathlib import Path
from typing import Any, Dict

class RulesLoader:
    """Loads and resolves domain-specific extraction rules from a JSON file."""

    def __init__(self, rules_path: Path) -> None:
        self.rules_path = rules_path
        self._rules: Dict[str, Any] = {}
        self._loaded = False

    def load(self) -> None:
        if self._loaded:
            return
        if self.rules_path.exists():
            self._rules = json.loads(self.rules_path.read_text(encoding="utf-8"))
        else:
            self._rules = {"default": {}}
        self._loaded = True

    def get_rules_for_domain(self, domain: str) -> Dict[str, Any]:
        self.load()
        # Try exact, then without leading www.
        rules = self._rules.get(domain)
        if rules is not None:
            return rules
        if domain.startswith("www."):
            alt = domain[4:]
            rules = self._rules.get(alt)
            if rules is not None:
                return rules
        return self._rules.get("default", {})

    def full_rules(self) -> Dict[str, Any]:
        self.load()
        return self._rules
