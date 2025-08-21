from currency_analyzer import CurrencyAnalyzer, CurrencyType, TrendDirection
from datetime import datetime, date, timedelta
import random
import numpy as np

def generate_sample_exchange_rates():
    """Generate realistic sample exchange rate data"""
    analyzer = CurrencyAnalyzer()
    
    # Major currency pairs with approximate real rates
    base_rates = {
        ('EUR', 'USD'): 1.0850,
        ('GBP', 'USD'): 1.2650,
        ('USD', 'JPY'): 149.50,
        ('USD', 'CHF'): 0.8750,
        ('USD', 'CAD'): 1.3580,
        ('AUD', 'USD'): 0.6580,
        ('NZD', 'USD'): 0.6120,
        ('EUR', 'GBP'): 0.8580,
        ('EUR', 'JPY'): 162.20,
        ('GBP', 'JPY'): 189.15,
        ('USD', 'CNY'): 7.2450,
        ('USD', 'INR'): 83.25,
        ('USD', 'BRL'): 5.1850,
        ('BTC', 'USD'): 42500.00,
        ('ETH', 'USD'): 2650.00
    }
    
    # Generate historical data for the past 90 days
    end_date = datetime.now()
    
    print("Generating historical exchange rate data...")
    
    rates_added = 0
    
    for (base, quote), initial_rate in base_rates.items():
        current_rate = initial_rate
        
        # Generate daily rates for past 90 days
        for days_back in range(90, 0, -1):
            rate_date = end_date - timedelta(days=days_back)
            
            # Add some realistic volatility
            if base == 'BTC' or base == 'ETH':
                # Crypto is more volatile
                daily_change = random.gauss(0, 0.03)
            elif quote == 'JPY':
                # JPY pairs have different volatility
                daily_change = random.gauss(0, 0.008)
            else:
                # Regular currency pairs
                daily_change = random.gauss(0, 0.006)
            
            current_rate *= (1 + daily_change)
            
            # Ensure positive rates
            current_rate = max(current_rate, 0.0001)
            
            # Add some intraday volatility for bid/ask
            spread_pct = 0.001 if base not in ['BTC', 'ETH'] else 0.002
            bid = current_rate * (1 - spread_pct)
            ask = current_rate * (1 + spread_pct)
            
            analyzer.add_exchange_rate(
                base_currency=base,
                quote_currency=quote,
                rate=current_rate,
                bid=bid,
                ask=ask,
                timestamp=rate_date,
                source='simulated'
            )
            
            rates_added += 1
        
        # Add some recent intraday rates (last 24 hours)
        for hours_back in range(24, 0, -1):
            rate_time = end_date - timedelta(hours=hours_back)
            
            # Smaller intraday movements
            hourly_change = random.gauss(0, 0.001)
            current_rate *= (1 + hourly_change)
            current_rate = max(current_rate, 0.0001)
            
            spread_pct = 0.001 if base not in ['BTC', 'ETH'] else 0.002
            bid = current_rate * (1 - spread_pct)
            ask = current_rate * (1 + spread_pct)
            
            analyzer.add_exchange_rate(
                base_currency=base,
                quote_currency=quote,
                rate=current_rate,
                bid=bid,
                ask=ask,
                timestamp=rate_time,
                source='simulated'
            )
            
            rates_added += 1
    
    # Generate daily aggregates
    print("Generating daily rate aggregates...")
    
    cursor = analyzer.conn.cursor()
    
    for (base, quote), _ in base_rates.items():
        for days_back in range(90, 0, -1):
            rate_date = (end_date - timedelta(days=days_back)).date()
            
            # Get all rates for this day
            cursor.execute('''
                SELECT rate FROM exchange_rates 
                WHERE base_currency = ? AND quote_currency = ? 
                AND date(timestamp) = ?
                ORDER BY timestamp
            ''', (base, quote, rate_date))
            
            day_rates = [row[0] for row in cursor.fetchall()]
            
            if day_rates:
                open_rate = day_rates[0]
                close_rate = day_rates[-1]
                high_rate = max(day_rates)
                low_rate = min(day_rates)
                
                # Calculate daily volatility
                if len(day_rates) > 1:
                    returns = [(day_rates[i] / day_rates[i-1] - 1) for i in range(1, len(day_rates))]
                    volatility = np.std(returns) if returns else 0
                else:
                    volatility = 0
                
                cursor.execute('''
                    INSERT OR REPLACE INTO daily_rates 
                    (base_currency, quote_currency, date, open_rate, high_rate, low_rate, close_rate, volatility)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (base, quote, rate_date, open_rate, high_rate, low_rate, close_rate, volatility))
    
    analyzer.conn.commit()
    
    print(f"Generated {rates_added} exchange rate records")
    return analyzer

def demonstrate_currency_analysis():
    """Demonstrate comprehensive currency analysis capabilities"""
    print("="*80)
    print("CURRENCY EXCHANGE RATE ANALYZER")
    print("="*80)
    
    # Generate sample data
    print("\nGenerating sample exchange rate data...")
    analyzer = generate_sample_exchange_rates()
    
    # Currency conversion examples
    print(f"\n1. CURRENCY CONVERSION EXAMPLES")
    print("-" * 50)
    
    conversions = [
        (1000, 'USD', 'EUR'),
        (5000, 'GBP', 'USD'),
        (100000, 'JPY', 'USD'),
        (2500, 'CAD', 'EUR'),
        (1, 'BTC', 'USD')
    ]
    
    for amount, from_curr, to_curr in conversions:
        try:
            result = analyzer.convert_currency(amount, from_curr, to_curr)
            print(f"{amount:,} {from_curr} = {result['converted_amount']:,.4f} {to_curr} "
                  f"(Rate: {result['rate']:.6f})")
        except Exception as e:
            print(f"Error converting {from_curr} to {to_curr}: {e}")
    
    # Trend analysis for major pairs
    print(f"\n2. CURRENCY PAIR TREND ANALYSIS")
    print("-" * 50)
    
    major_pairs = [
        ('EUR', 'USD'),
        ('GBP', 'USD'),
        ('USD', 'JPY'),
        ('AUD', 'USD'),
        ('USD', 'CHF')
    ]
    
    print(f"{'Pair':<10} {'Current Rate':<12} {'30d Change':<12} {'Trend':<10} {'Volatility':<12} {'RSI':<8}")
    print("-" * 75)
    
    for base, quote in major_pairs:
        analysis = analyzer.analyze_currency_trends(base, quote, 30)
        
        if 'error' not in analysis:
            print(f"{base}/{quote:<6} {analysis['current_rate']:<12.4f} "
                  f"{analysis['price_change_pct']:<11.2f}% {analysis['trend_direction']:<10} "
                  f"{analysis.get('volatility', 0):<11.4f} {analysis.get('rsi', 0):<7.1f}")
        else:
            print(f"{base}/{quote:<6} {'N/A':<12} {'N/A':<12} {'N/A':<10} {'N/A':<12} {'N/A':<8}")
    
    # Currency strength analysis
    print(f"\n3. CURRENCY STRENGTH INDEX")
    print("-" * 50)
    
    strength_index = analyzer.get_currency_strength_index()
    
    print(f"{'Currency':<10} {'Strength Score':<15} {'Rating':<10}")
    print("-" * 40)
    
    for currency, score in strength_index.items():
        if score > 2:
            rating = "Very Strong"
        elif score > 0.5:
            rating = "Strong"
        elif score > -0.5:
            rating = "Neutral"
        elif score > -2:
            rating = "Weak"
        else:
            rating = "Very Weak"
        
        print(f"{currency:<10} {score:<15.2f} {rating:<10}")
    
    # Volatility analysis
    print(f"\n4. VOLATILITY ANALYSIS (30-day)")
    print("-" * 50)
    
    print(f"{'Currency Pair':<12} {'Volatility':<12} {'Risk Level':<12}")
    print("-" * 40)
    
    for base, quote in major_pairs:
        volatility = analyzer.calculate_volatility(base, quote, 30)
        
        if volatility:
            if volatility > 0.15:
                risk_level = "High"
            elif volatility > 0.08:
                risk_level = "Medium"
            else:
                risk_level = "Low"
            
            print(f"{base}/{quote:<8} {volatility:<12.4f} {risk_level:<12}")
        else:
            print(f"{base}/{quote:<8} {'N/A':<12} {'N/A':<12}")
    
    # Currency correlations
    print(f"\n5. CURRENCY CORRELATIONS (30-day)")
    print("-" * 50)
    
    correlation_pairs = [
        ('EUR', 'GBP'),
        ('EUR', 'CHF'),
        ('AUD', 'NZD'),
        ('USD', 'CHF'),
        ('CAD', 'AUD')
    ]
    
    print(f"{'Currency Pair':<15} {'Correlation':<12} {'Relationship':<15}")
    print("-" * 45)
    
    for curr1, curr2 in correlation_pairs:
        correlation = analyzer.calculate_currency_correlation(curr1, curr2, 'USD', 30)
        
        if correlation is not None:
            if correlation > 0.7:
                relationship = "Strong Positive"
            elif correlation > 0.3:
                relationship = "Moderate Positive"
            elif correlation > -0.3:
                relationship = "Weak"
            elif correlation > -0.7:
                relationship = "Moderate Negative"
            else:
                relationship = "Strong Negative"
            
            print(f"{curr1}/{curr2:<11} {correlation:<12.3f} {relationship:<15}")
        else:
            print(f"{curr1}/{curr2:<11} {'N/A':<12} {'N/A':<15}")
    
    # Arbitrage opportunities
    print(f"\n6. ARBITRAGE OPPORTUNITY DETECTION")
    print("-" * 50)
    
    arbitrage_opportunities = analyzer.detect_arbitrage_opportunities(min_profit_pct=0.01)
    
    if arbitrage_opportunities:
        print(f"Found {len(arbitrage_opportunities)} potential arbitrage opportunities:")
        print(f"\n{'Path':<25} {'Profit %':<10} {'Profit ($)':<12} {'Investment':<12}")
        print("-" * 65)
        
        for opp in arbitrage_opportunities[:5]:
            print(f"{opp.path:<25} {opp.profit_pct:<10.3f} "
                  f"${opp.profit_amount:<11,.0f} ${opp.investment_amount:<11,.0f}")
        
        print(f"\nNOTE: These are theoretical opportunities. Real trading involves:")
        print("- Transaction costs and spreads")
        print("- Execution delays")
        print("- Market liquidity constraints")
        print("- Regulatory requirements")
        
    else:
        print("No significant arbitrage opportunities detected.")
        print("This suggests efficient pricing in the current market.")
    
    # Daily market summary
    print(f"\n7. DAILY MARKET SUMMARY")
    print("-" * 50)
    
    daily_summary = analyzer.generate_daily_summary()
    
    print(f"Market Date: {daily_summary['date']}")
    print(f"Average Market Volatility: {daily_summary['market_volatility']:.4f}")
    print(f"Strongest Currency: {daily_summary['strongest_currency']}")
    print(f"Weakest Currency: {daily_summary['weakest_currency']}")
    print(f"Arbitrage Opportunities: {daily_summary['arbitrage_opportunities_count']}")
    
    print(f"\nTop Performing Pairs Today:")
    
    # Sort pairs by performance
    sorted_pairs = sorted(
        daily_summary['major_pairs_performance'],
        key=lambda x: x['change_pct'],
        reverse=True
    )
    
    print(f"{'Pair':<10} {'Rate':<12} {'Change %':<10} {'Trend':<10}")
    print("-" * 45)
    
    for pair_data in sorted_pairs[:5]:
        print(f"{pair_data['pair']:<10} {pair_data['current_rate']:<12.4f} "
              f"{pair_data['change_pct']:<9.2f}% {pair_data['trend']:<10}")
    
    # Risk analysis
    print(f"\n8. RISK ANALYSIS & RECOMMENDATIONS")
    print("-" * 50)
    
    # High volatility warning
    high_vol_pairs = [(base, quote) for base, quote in major_pairs 
                      if analyzer.calculate_volatility(base, quote, 30) and 
                      analyzer.calculate_volatility(base, quote, 30) > 0.12]
    
    if high_vol_pairs:
        print("HIGH VOLATILITY WARNING:")
        for base, quote in high_vol_pairs:
            vol = analyzer.calculate_volatility(base, quote, 30)
            print(f"  {base}/{quote}: {vol:.4f} - Exercise caution in trading")
    
    # Currency strength recommendations
    strongest = daily_summary['strongest_currency']
    weakest = daily_summary['weakest_currency']
    
    if strongest and weakest:
        print(f"\nTRADING RECOMMENDATIONS:")
        print(f"  BULLISH: Consider long positions in {strongest}")
        print(f"  BEARISH: Consider short positions in {weakest}")
        print(f"  PAIR TRADE: Consider {strongest}/{weakest} long position")
    
    # Market efficiency observation
    if daily_summary['arbitrage_opportunities_count'] == 0:
        print(f"\nMARKET EFFICIENCY: No arbitrage opportunities suggest efficient pricing")
    else:
        print(f"\nMARKET INEFFICIENCY: {daily_summary['arbitrage_opportunities_count']} "
              f"arbitrage opportunities detected")
    
    print(f"\n9. ECONOMIC CALENDAR IMPACT")
    print("-" * 50)
    print("Key economic events that may affect currency rates:")
    print("  - Central bank interest rate decisions")
    print("  - GDP releases")
    print("  - Employment data")
    print("  - Inflation reports")
    print("  - Geopolitical events")
    print("\nRECOMMENDation: Monitor economic calendar for high-impact events")
    
    analyzer.close()
    
    print(f"\nCurrency exchange rate analysis completed!")

if __name__ == "__main__":
    demonstrate_currency_analysis()