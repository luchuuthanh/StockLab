[
  {
    "id": 28448393,
    "name": "RRT-GATEWAY-PROTECT",
    "enforcement": "active",
    "conditions": {
      "ref_name": {
        "exclude": [],
        "include": [
          "refs/heads/research/rrt-gateway-trusted"
        ]
      }
    },
    "rules": [
      {
        "type": "deletion"
      },
      {
        "type": "non_fast_forward"
      },
      {
        "type": "update"
      }
    ],
    "bypass": []
  },
  {
    "id": 28448688,
    "name": "RRT-PRODUCT-PROTECT",
    "enforcement": "active",
    "conditions": {
      "ref_name": {
        "exclude": [],
        "include": [
          "refs/heads/research/rrt-lock07-pilot"
        ]
      }
    },
    "rules": [
      {
        "type": "update"
      }
    ],
    "bypass": [
      {
        "actor_id": 6002655,
        "actor_type": "Integration",
        "bypass_mode": "always"
      }
    ]
  },
  {
    "id": 28448808,
    "name": "RRT-PRODUCT-SAFETY",
    "enforcement": "active",
    "conditions": {
      "ref_name": {
        "exclude": [],
        "include": [
          "refs/heads/research/rrt-lock07-pilot"
        ]
      }
    },
    "rules": [
      {
        "type": "deletion"
      },
      {
        "type": "non_fast_forward"
      }
    ],
    "bypass": []
  }
]
Prior negative update probe: d89e81b28832e7ecf41d8dd8b618ef667d598b25. Configuration verification only for deletion and force push; no destructive test. Positive App write under active rules pending. Repository-level real key isolation and admin configuration boundary unresolved. No main, settings or real key changes. Next prepare trusted consumer and credential isolation before positive test.