"""Downloadable, private-use equity research report generated from analysis data."""
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether

INK = colors.HexColor("#142638")
TEAL = colors.HexColor("#087f81")
MUTED = colors.HexColor("#536779")


def _fmt(value, percentage=False, decimals=2):
    if value is None:
        return "N/A"
    return f"{value * (100 if percentage else 1):,.{decimals}f}" + ("%" if percentage else "")


def build(analysis, company_data):
    """Build PDF in memory. No files or credentials are stored."""
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.5*cm, rightMargin=1.5*cm,
                            topMargin=1.6*cm, bottomMargin=1.5*cm, title="StockLens Equity Research")
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="SLTitle", fontName="Helvetica-Bold", fontSize=24, leading=28, textColor=INK, spaceAfter=10))
    styles.add(ParagraphStyle(name="SLHead", fontName="Helvetica-Bold", fontSize=13, leading=17, textColor=TEAL, spaceBefore=12, spaceAfter=6, keepWithNext=True))
    styles.add(ParagraphStyle(name="SLBody", fontName="Helvetica", fontSize=9, leading=13, textColor=INK, spaceAfter=5, alignment=TA_LEFT))
    styles.add(ParagraphStyle(name="SLCell", fontName="Helvetica", fontSize=8, leading=11, textColor=INK))
    styles.add(ParagraphStyle(name="SLWhite", fontName="Helvetica-Bold", fontSize=8, leading=11, textColor=colors.white))
    story = []
    def para(value, style="SLBody"):
        return Paragraph(escape(str(value)), styles[style])
    def table(rows, widths):
        formatted = [[para(cell, "SLWhite" if i == 0 else "SLCell") for cell in row] for i,row in enumerate(rows)]
        t = Table(formatted, colWidths=[w*doc.width for w in widths], repeatRows=1, hAlign="LEFT")
        t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),INK),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#f2f6f8")]),
                               ("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),7),("BOTTOMPADDING",(0,0),(-1,-1),7),
                               ("LINEBELOW",(0,0),(-1,0),.5,TEAL)]))
        story.append(t)
    def head(value):
        story.append(para(value,"SLHead"))
    story.append(para("StockLens | Equity research", "SLTitle"))
    story.append(para("Historical data: "+analysis["start"]+" to "+analysis["end"]+" | "+analysis["currency"]+
                      " | Benchmark: "+analysis["benchmark"]+" | "+str(analysis["observations"])+" common sessions"))
    story.append(para("Source: "+analysis["source"]+". Daily prices may be delayed or provisional; index performance is price-only. Research for personal use, not a forecast."))
    head("Returns and risk")
    rows = [["Symbol","Reported close","Total return","CAGR","Volatility","Sharpe","Drawdown"]]
    for stock in analysis["stocks"]:
        m = stock["metrics"]
        rows.append([stock["symbol"],_fmt(stock["last_close"]),_fmt(m["total_return"],True),_fmt(m["cagr"],True),
                     _fmt(m["volatility"],True),_fmt(m["sharpe"]),_fmt(m["max_drawdown"],True)])
    m = analysis["benchmark_metrics"]
    rows.append([analysis["benchmark"],"Index",_fmt(m["total_return"],True),_fmt(m["cagr"],True),
                 _fmt(m["volatility"],True),_fmt(m["sharpe"]),_fmt(m["max_drawdown"],True)])
    table(rows,[.16,.17,.14,.13,.14,.10,.16])
    for stock in analysis["stocks"]:
        head(stock["symbol"]+" | Technical indicators")
        t=stock.get("technical",{})
        table([["Indicator","Value","Indicator","Value"],
               ["RSI (14)",_fmt(t.get("rsi14")),"MACD (12/26)",_fmt(t.get("macd"))],
               ["SMA (20)",_fmt(t.get("sma20")),"MACD signal (9)",_fmt(t.get("macd_signal"))],
               ["SMA (50)",_fmt(t.get("sma50")),"SMA (200)",_fmt(t.get("sma200"))],
               ["EMA (12)",_fmt(t.get("ema12")),"EMA (26)",_fmt(t.get("ema26"))]],[.29,.21,.29,.21])
        story.append(para("Technical indicators use adjusted daily closing prices; values are as of "+stock["as_of"]+"."))
        d=company_data.get(stock["symbol"])
        if not d:
            story.append(para("Additional fundamentals and news were not fetched for this listing."))
            continue
        f=d.get("fundamentals") or {}
        head("Company fundamentals")
        story.append(para((f.get("name") or stock["symbol"])+" | "+(f.get("sector") or "Sector unavailable")+" | "+(f.get("industry") or "Industry unavailable")))
        table([["Metric","Value","Metric","Value"],
               ["Market cap ("+(f.get("currency") or analysis["currency"])+")",_fmt(f.get("market_cap"),decimals=0),"Trailing P/E",_fmt(f.get("trailing_pe"))],
               ["Forward P/E",_fmt(f.get("forward_pe")),"P/B",_fmt(f.get("price_to_book"))],
               ["ROE",_fmt(f.get("roe"),True),"Debt/equity",_fmt(f.get("debt_to_equity"))+"x" if f.get("debt_to_equity") is not None else "N/A"],
               ["Trailing EPS",_fmt(f.get("trailing_eps")),"Profit margin",_fmt(f.get("profit_margin"),True)]],[.29,.21,.29,.21])
        story.append(para("Provider snapshot retrieved "+d.get("retrieved_at","unknown")+". Fundamentals are not point-in-time backtest inputs."))
        if d.get("quarterly"):
            head("Quarterly reported results ("+(f.get("financial_currency") or "provider currency unspecified")+")")
            table([["Quarter end","Revenue","Net income"]]+[[q["quarter_end"],_fmt(q["revenue"],decimals=0),_fmt(q["net_income"],decimals=0)] for q in d["quarterly"]],[.25,.375,.375])
        if d.get("news"):
            head("Recent headlines")
            for item in d["news"][:5]:
                story.append(para(item["title"]+" — "+(item["publisher"] or "Publisher unknown")+" | "+(item["published_at"] or "Date unavailable")+" | "+item["tone"]["label"]))
        if d.get("errors"):
            story.append(para("Unavailable sections: "+", ".join(d["errors"])+"."))
    if analysis.get("portfolio"):
        p=analysis["portfolio"]; m=p["strategy_metrics"]
        head("Hypothetical portfolio backtest")
        story.append(para("Return "+_fmt(m["total_return"],True)+" | benchmark "+_fmt(p["benchmark_metrics"]["total_return"],True)+" | maximum drawdown "+_fmt(m["max_drawdown"],True)))
        table([["Symbol","Score","Target weight"]]+[[r["asset"],_fmt(r["score"]),_fmt(r["weight"],True)] for r in p["rankings"]],[.35,.3,.35])
    head("Method and limitations")
    story.append(para("Adjusted closing prices, aligned common sessions, 252 sessions per year, zero risk-free rate. News tone is a simple English keyword count, not verified article sentiment. Missing fields are not replaced by estimates. Historical results cannot establish future performance."))
    def footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(TEAL);canvas.line(1.5*cm,1.1*cm,A4[0]-1.5*cm,1.1*cm)
        canvas.setFont("Helvetica",8);canvas.setFillColor(MUTED)
        canvas.drawString(1.5*cm,.65*cm,"StockLens | Personal research")
        canvas.drawRightString(A4[0]-1.5*cm,.65*cm,"Page "+str(document.page))
        canvas.restoreState()
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return buf.getvalue()
