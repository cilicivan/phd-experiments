
import os
import re
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# Folder paths and labels
parent_directory = '../europe_10_v1/30-4/' 
folders = {
    "proxy-mity 1.0":   parent_directory + "proximity_1.0",
    "proxy-mity 0.9":    parent_directory+ "proximity_0.9",
    "Dec-SARSA":      parent_directory + "dec-sarsa",
    "QEdgeProxy":   parent_directory + "qedgeproxy",
}


pattern = re.compile(r'n(\d+)_c(\d+)\.csv')

# Prepare data
qos_data = []  # list of (label, qos_rate)
# Analyze each folder
for label, path in folders.items():
    for filename in os.listdir(path):
        match = pattern.match(filename)
        if match:
            file_path = os.path.join(path, filename)
            df = pd.read_csv(file_path)
            #latencies = df['Latency (ms)'].tolist()
            last_500 = df.tail(100)
            latencies = last_500['Latency (ms)'].tolist()

            if latencies:
                rate_below_80 = sum((l < 80 and l > 0) for l in latencies) / len(latencies)
                qos_data.append((label, rate_below_80))

# Convert to DataFrame
qos_df = pd.DataFrame(qos_data, columns=['Setup', 'QoS_Rate'])

# Plot Violin Plot
plt.figure(figsize=(10, 6))
sns.violinplot(x='Setup', y='QoS_Rate', data=qos_df, inner='box', cut=0, palette="Set2")
#plt.title('Distribution of Client QoS Success Rates')
plt.ylabel('QoS Sucess Percentage (requests < 80ms)')
plt.xlabel('Strategy')
plt.ylim(0, 1)

plt.axhline(0.9, color='red', linestyle='--', label='QoS Target (90%)')

plt.grid(True, linestyle='--', alpha=0.7)
plt.legend(loc='lower right')
plt.tight_layout()
plt.savefig('plots/qos_violin_plot.pdf', format='pdf', bbox_inches='tight')
plt.show()
