# data/

Generated datasets are saved here. CSV files are **not committed** to Git,
because they can be rebuilt exactly from code with a fixed seed:

```bash
python -m ml.data_generation.generate_dataset --rows 5000 --seed 42
```

All data in this folder is **simulated**. It is not real telecom customer data.
