# GitSkills Reuse

MSR 2027 Mining Challenge project studying how agent skills are reused across GitHub repositories.

## Setup
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
git clone https://github.com/giuseppedestefanis/gitskills-sample data/sample
unzip data/sample/agent_skills_sample.zip -d data/sample
```

The `data/` folder is not committed to Git.

## Structure
- `notebooks/`: exploration
- `src/`: analysis scripts
- `results/`: tables and figures
- `paper/`: paper files
