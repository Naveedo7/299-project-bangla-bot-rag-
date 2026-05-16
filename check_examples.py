import pandas as pd

# Load your new dataset
df = pd.read_csv("Dataset_Proverbs.csv")

# Count how many rows contain the word "উদাহরণ" (Example) in the Output column
example_count = df['Output'].astype(str).str.contains('উদাহরণ').sum()

print(f"Total Idioms: {len(df)}")
print(f"Idioms with Examples: {example_count}")
