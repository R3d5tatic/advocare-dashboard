import pandas as pd

def find_optimal_robux_prices(limit=50000, top_n=100):
    data = []
    for price in range(1, limit + 1):
        raw_cut = price * 0.7
        rounded_cut = int(round(raw_cut))
        effective_cut_pct = rounded_cut / price
        data.append({
            "Price": price,
            "Raw Dev Cut": round(raw_cut, 2),
            "Rounded Dev Cut": rounded_cut,
            "Effective % to Dev": round(effective_cut_pct * 100, 2)
        })

    df = pd.DataFrame(data)
    top_effective = df.sort_values(by="Effective % to Dev", ascending=False).head(top_n)
    
    print("### Top {} Robux Prices by Effective Developer Cut (1–10,000)\n".format(top_n))
    print("| Price | Raw Dev Cut | Rounded Dev Cut | Effective % to Dev |")
    print("|-------|--------------|------------------|---------------------|")
    for _, row in top_effective.iterrows():
        print("| {:>5} | {:>12} | {:>16} | {:>19}% |".format(
            row["Price"], row["Raw Dev Cut"], row["Rounded Dev Cut"], row["Effective % to Dev"]
        ))

if __name__ == "__main__":
    find_optimal_robux_prices()
