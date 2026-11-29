import pandas as pd
import json

df = pd.read_csv('scratch/kernel_out/results/matrix.csv')

pivot = df.pivot(index='instance_id', columns='variant', values='resolved')
scorable_tasks = df[df['scorable'] == True]['instance_id'].unique()
both_fail = pivot.loc[scorable_tasks][(pivot.loc[scorable_tasks]['V0_champion'] == 0) & (pivot.loc[scorable_tasks]['V10_clean40'] == 0)].index

print(f"Total scorable tasks evaluated: {len(scorable_tasks)}")
print(f"Scorable tasks failed by both: {len(both_fail)}")

records = []
for tid in both_fail:
    v0 = df[(df['instance_id'] == tid) & (df['variant'] == 'V0_champion')].iloc[0]
    v10 = df[(df['instance_id'] == tid) & (df['variant'] == 'V10_clean40')].iloc[0]
    records.append({
        'task': tid,
        'repo': v0['repo'].split('/')[-1],
        'v0_exit': v0['test_exit_code'],
        'v10_exit': v10['test_exit_code'],
        'v0_patch': v0['patch_chars'],
        'v10_patch': v10['patch_chars'],
        'v0_calls': v0['tool_calls'],
        'v10_calls': v10['tool_calls'],
        'v0_dur': round(v0['duration_s'], 1),
        'v10_dur': round(v10['duration_s'], 1)
    })

rep_df = pd.DataFrame(records)
print(rep_df.to_string())
