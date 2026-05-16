# Clinical Pathway Execution Collaborative Check-in System

Gamify clinical pathway execution deviations as checkpoint challenges, where attending physicians, department heads, and quality control offices each see their node completion rates like a team check-in battle.

## Project Overview

Clinical-Pathway-Gamified-Handoff is a tool that gamifies clinical pathway execution supervision through a checkpoint check-in mechanism, allowing medical teams to collaboratively complete pathway tasks in a team-based format, improving execution rates and compliance.

## Core Features

- **Checkpoint Check-in Engine**: Transforms clinical pathway nodes into checkable checkpoints, supporting on-time/overdue/deviation status determination
- **Team Scoring System**: The three roles of attending physician, department head, and quality control office each accumulate points into a team total score
- **Multi-role Dashboard**: Streamlit visualization interface with role switching and data filtering
- **CLI Tool**: Command line to view progress, deviation lists, team rankings, and generate reports

## Technical Architecture

- **Rule Engine**: Python (field mapping + status judgment + score calculation)
- **Frontend**: React (board interface) + Streamlit (dashboard)
- **CLI**: Click framework
- **Data**: YAML pathway definitions + CSV execution records

### System Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                        CLI Tool Layer                           │
│  view-progress | view-deviations | view-rankings | generate-report│
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Streamlit Dashboard                        │
│   Role Switch │ Gantt Chart │ Team Rankings │ Deviation List   │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                       Engine Layer                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐        │
│  │ NodeStatus   │  │ Checkpoint   │  │ MultiRoleFilter   │        │
│  │ Engine       │  │ Engine       │  │                  │        │
│  └──────────────┘  └──────────────┘  └──────────────────┘        │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                       Data Layer                                │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐        │
│  │ PathwayLoader│  │ FieldMapper  │  │ ConfigManager    │        │
│  └──────────────┘  └──────────────┘  └──────────────────┘        │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                   YAML/CSV Data Files                          │
│  pathway_definitions │ execution_records │ config                │
└─────────────────────────────────────────────────────────────────┘
```

### Core Module Description

| Module | File | Function |
|--------|------|----------|
| Data Model | `data/pathway_schema.py` | Clinical pathway data structure definition |
| Execution Record | `data/execution_schema.py` | Node execution record data model |
| Data Loader | `data/pathway_loader.py` | YAML/CSV data loading and validation |
| Node Status Engine | `engine/node_status_engine.py` | Time window judgment and status calculation |
| Checkpoint Engine | `engine/checkpoint_engine.py` | Checkpoint completion rate and team scoring |
| Multi-role Filter | `engine/multi_role_filter.py` | Role permissions and data filtering |
| Field Mapper | `utils/field_mapper.py` | HIS field name standardization |
| Config Manager | `config/config_manager.py` | YAML config loading and hot reload |
| Logger | `utils/logger.py` | Unified logging management |
| Data Export | `utils/exporter.py` | CSV/JSON/Excel export |

### API Reference

#### PathwayLoader

```python
from data.pathway_loader import PathwayLoader

loader = PathwayLoader(pathways_yaml, executions_csv)
pathways = loader.load_pathways()      # Load pathway definitions
executions = loader.load_executions()  # Load execution records
```

#### NodeStatusEngine

```python
from engine.node_status_engine import NodeStatusEngine

engine = NodeStatusEngine(pathways, executions)
results = engine.evaluate_all_executions()
stats = engine.compute_execution_stats(results)
```

#### CheckpointEngine

```python
from engine.checkpoint_engine import CheckpointEngine

engine = CheckpointEngine(results)
scores = engine.compute_team_scores()  # Compute team scores
rankings = engine.aggregate_team_score(scores)
```

#### MultiRoleFilter

```python
from engine.multi_role_filter import MultiRoleFilter, RoleType, create_filter_for_role

filter_qc = create_filter_for_role(RoleType.QC)
filtered = filter_qc.filter_status_results(results)
```

### CLI Commands

```bash
# View check-in progress
python -m cli.cli view-progress --role qc --format json

# View deviation list
python -m cli.cli view-deviations --role qc --format json

# View team rankings
python -m cli.cli view-rankings --period month --format table

# Generate report
python -m cli.cli generate-report --format html --output report.html
```

### Role Permissions

| Role | Visible Scope | Description |
|------|--------------|-------------|
| Quality Control Office (QC) | All data | Can view execution status of all pathways, departments, and doctors in the hospital |
| Department Head | Department data | Can view department members' execution data and team scores |
| Attending Physician | Personal data | Can only view pathway execution progress for patients under their care |

## Use Cases

- Quality Control Office: Monitor hospital-wide clinical pathway execution and intervene in deviations in a timely manner
- Department Head: View department team score rankings and urge subordinates to complete nodes on time
- Attending Physician: Track pathway execution progress for patients under their care

## Data Format

### Clinical Pathway YAML Format

```yaml
pathways:
  - id: pathway_001
    name: Community-Acquired Pneumonia
    disease_code: J18
    nodes:
      - id: node_001
        name: Admission Assessment
        type: assessment
        department: respiratory
        time_window:
          earliest_offset: 0
          latest_offset: 1
```

### Execution Record CSV Format

```csv
patient_id,pathway_id,node_id,execution_time,execution_result,executor
P001,pathway_001,node_001,2024-01-01 10:00,completed,Dr.Wang
```

## Contributing

Pull Requests and Issues are welcome!

### Development Environment Setup

```bash
# Clone the repository
git clone <repo-url>
cd clinical-pathway-gamified-handoff

# Install dependencies
pip install -r requirements.txt

# Run tests
pytest tests/ -v

# Code formatting
black .

# Type checking
mypy .
```

### Code Standards

- Follow PEP 8 specifications
- Use type hints
- All new features require unit tests
- Update this documentation when necessary

### Branch Strategy

- `main`: Main branch, kept stable
- `develop`: Development branch
- Feature branches: `feature/xxx`
- Bugfix branches: `bugfix/xxx`

## License

This project is licensed under the MIT License.

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
