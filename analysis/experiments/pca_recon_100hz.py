from ptbxl_loader import load_record

import polars as pl
import numpy as np
import matplotlib.pyplot as plt
import wfdb
from pathlib import Path

DATABASE = (
    Path.cwd().parent
    / "datasets"
    / "ptb-xl-a-large-publicly-available-electrocardiography-dataset-1.0.3"
)

RECORDS100_DIR = DATABASE / "records100"

metadata = pl.read_csv(
    DATABASE / "ptbxl_database.csv"
)

print("Database exists:", DATABASE.exists())
print("100 Hz records exist:", RECORDS100_DIR.exists())
print("Metadata shape:", metadata.shape)

print(metadata.schema)