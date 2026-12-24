"""Word list v2: one mapping table, spelling -> skill name (pre-mortem R3.1, R3.2).

Every pattern runs on the LOWER-CASED ad text; `exact` patterns run on the original text (for
names like R and Go that are normal words or letters in lower case). `ignore` phrases are cut
out first ("kein Führerschein"). Patterns use Rust regex syntax (Polars): no look-ahead or
look-behind. Any change that finds more or fewer skills needs WORDLIST_VERSION + 1: all saved
texts are then searched again, so a new word never looks like a new trend.
"""

from __future__ import annotations

from dataclasses import dataclass

WORDLIST_VERSION = 2


@dataclass(frozen=True)
class Skill:
    name: str
    group: str
    pattern: str = ""
    exact: str = ""
    ignore: str = ""
    since: int = 1  # word-list version that added it (the M4 label sheet has only the v1 skills)


_STATS = r"(?:Python|SAS|SPSS|Stata|SQL|MATLAB|Matlab|Julia)"
_AI_WORD = r"(?:\bllms?\b|\bai\b|\bki\b|\bgenai\b|\bmcp\b|agent|prompt|embedding|chatbot|langchain|vektor|vector)"
_END = r"(?:[,;.)/]|\s+[^&+\s]|\s*$)"  # what may follow a one-letter name: "R&D" must not match

SKILLS = [
    # AI
    Skill(
        "AI (general)", "AI", r"\bki\b|künstliche[nr]? intelligenz|\bai\b|artificial intelligence"
    ),
    Skill(
        "Generative AI / LLMs",
        "AI",
        r"generative[nrs]? (?:ki|ai)\b|\bgen-?ai\b|\bllms?\b|large language model|sprachmodell",
    ),
    Skill("ChatGPT", "AI", r"chat-?gpt"),
    Skill("Copilot", "AI", r"\bco-?pilot\b"),
    Skill("Prompting", "AI", r"\bprompt(?:s|ing|-?engineering| engineering)\b"),
    Skill(
        "Machine learning", "AI", r"machine[- ]learning|maschinelle[ns]? lernen|deep[- ]learning"
    ),
    Skill(
        "AI agents",
        "AI",
        r"\bai[- ]agents?\b|\bki[- ]?agent(?:en)?\b|\bagentic\b|\bmulti[- ]agent|\bagentenbasiert",
        ignore=r"agentic marketing platform",  # one employer's slogan, in over 200 ads
        since=2,
    ),
    Skill(
        "MCP",
        "AI",
        r"\bmcps?\b|model context protocol",
        ignore=r"microsoft certified professionals?(?:\s*\(mcps?\))?",
        since=2,
    ),
    Skill(  # "RAG" is also a German company: the short form needs an AI word close by
        "RAG",
        "AI",
        rf"retrieval[- ]augmented|\brag\b[\s\S]{{0,120}}{_AI_WORD}|{_AI_WORD}[\s\S]{{0,120}}\brag\b",
        ignore=r"\brag[- ]?(?:aktiengesellschaft|stiftung|ag\b)",
        since=2,
    ),
    Skill(
        "Knowledge graph",
        "AI",
        r"\bknowledge[- ]graphs?\b|\bwissensgraph|\bgraph(?:en)?[- ]?(?:datenbank|databases?\b|db\b)|\bneo4j\b",
        since=2,
    ),
    # data
    Skill("SQL", "Data", r"\b(?:t-|pl/|my|postgre)?sql\b"),
    Skill("Power BI", "Data", r"\bpower[- ]?bi\b"),
    Skill("Tableau", "Data", r"\btableau\b"),
    Skill("Qlik", "Data", r"\bqlik"),
    Skill("ETL", "Data", r"\b(?:etl|elt)\b"),
    Skill("Databricks", "Data", r"\bdatabricks\b"),
    Skill("Snowflake", "Data", r"\bsnowflake\b"),
    Skill("Apache Spark", "Data", r"\b(?:apache spark|pyspark)\b"),
    Skill("dbt", "Data", r"\bdbt\b"),
    Skill("Data warehouse", "Data", r"data[- ]?warehouse|\bdwh\b"),
    Skill("Data analysis", "Data", r"datenanalyse|data analy(?:sis|tics)"),
    Skill("Statistics", "Data", r"\bstatisti(?:k|sch|cs|cal)"),
    # programming
    Skill("Python", "Programming", r"\bpython\b"),
    Skill(
        "R",
        "Programming",
        r"\brstudio\b",
        exact=rf"\b{_STATS}\s*(?:,|/|und|oder|and|or)\s*R{_END}"
        rf"|\bR\s*(?:,|/|und|oder|and|or)\s*{_STATS}\b"
        rf"|\b(?:mit|in|with|using)\s+R{_END}|\bR-(?:Programmierung|Kenntnisse)",
    ),
    Skill("Java", "Programming", r"\bjava\b", ignore=r"java script"),
    Skill("JavaScript", "Programming", r"\bjava ?script\b"),
    Skill("TypeScript", "Programming", r"\btypescript\b"),
    Skill("C++", "Programming", r"\bc\+\+"),
    Skill("C# / .NET", "Programming", r"\bc#|\bdot ?net\b|(?:^|[\s(/,])\.net\b"),
    Skill(
        "Go",
        "Programming",
        r"\bgolang\b",
        exact=r"\b(?:Java|Python|Rust|Kotlin|TypeScript)\s*(?:,|/|und|oder|and|or)\s*Go(?:[,;.)/\s]|$)"
        r"|\bGo\s*(?:,|/|und|oder|and|or)\s*(?:Java|Python|Rust|Kotlin|TypeScript)\b",
    ),
    Skill("PHP", "Programming", r"\bphp\b"),
    Skill("Kotlin", "Programming", r"\bkotlin\b"),
    Skill("Rust", "Programming", exact=r"\bRust\b"),
    Skill("ABAP", "Programming", r"\babap\b"),
    Skill("VBA", "Programming", r"\bvba\b"),
    Skill("MATLAB", "Programming", r"\bmatlab\b"),
    Skill("React", "Programming", r"\breact(?:\.?js| native)\b", exact=r"\bReact\b"),
    Skill("Angular", "Programming", r"\bangular\b"),
    Skill("Node.js", "Programming", r"\bnode\.?js\b"),
    Skill("HTML / CSS", "Programming", r"\bhtml5?\b|\bcss3?\b"),
    # cloud and IT operations
    Skill("AWS", "Cloud & IT", r"\baws\b|amazon web services"),
    Skill("Azure", "Cloud & IT", r"\bazure\b"),
    Skill("Google Cloud", "Cloud & IT", r"\bgcp\b|google cloud"),
    Skill("Docker", "Cloud & IT", r"\bdocker\b"),
    Skill("Kubernetes", "Cloud & IT", r"\bkubernetes\b|\bk8s\b"),
    Skill("Terraform", "Cloud & IT", r"\bterraform\b"),
    Skill("Linux", "Cloud & IT", r"\blinux\b"),
    Skill("Git", "Cloud & IT", r"\bgit\b|\bgithub\b|\bgitlab\b"),
    Skill("CI/CD", "Cloud & IT", r"\bci ?/ ?cd\b"),
    Skill("Active Directory", "Cloud & IT", r"active directory|\bentra id\b"),
    Skill("ITIL", "Cloud & IT", r"\bitil\b"),
    Skill(
        "IT security",
        "Cloud & IT",
        r"it-sicherheit|it[- ]security|cyber ?-?security|iso ?/?(?:iec )?27001",
    ),
    # office
    Skill(
        "Excel",
        "Office",
        r"\bexcel(?:\b|kenntnis)",
        ignore=r"\b(?:to|you|we|who|will) excel\b|\bexcel at\b",
    ),
    Skill(
        "MS Office",
        "Office",
        r"\b(?:ms|microsoft)[- ]?office|\boffice[- ]?(?:365|kenntnis|anwend|paket|produkt|programm|suite|software)"
        r"|\b(?:m|microsoft )365\b|\bpowerpoint\b",
    ),
    Skill("SharePoint", "Office", r"\bshare ?point\b"),
    Skill("Microsoft Teams", "Office", r"\b(?:ms|microsoft)[- ]teams\b"),
    # business software
    Skill("SAP", "Business software", r"\bsap\b"),
    Skill("DATEV", "Business software", r"\bdatev\b"),
    Skill("Salesforce", "Business software", r"\bsalesforce\b"),
    Skill("HubSpot", "Business software", r"\bhubspot\b"),
    Skill(
        "Microsoft Dynamics",
        "Business software",
        r"\bdynamics (?:365|nav|ax|crm)\b|\bnavision\b|\bbusiness central\b",
    ),
    Skill("Lexware", "Business software", r"\blexware\b"),
    Skill("ServiceNow", "Business software", r"\bservice ?now\b"),
    Skill("Jira / Confluence", "Business software", r"\bjira\b|\bconfluence\b"),
    Skill("ERP system", "Business software", r"\berp\b"),
    Skill("CRM system", "Business software", r"\bcrm\b"),
    # marketing and design
    Skill(
        "SEO / SEA",
        "Marketing & design",
        r"\bseo\b|suchmaschinenoptimierung|search engine opti",
        exact=r"\bSEA\b",
    ),
    Skill("Google Analytics", "Marketing & design", r"google analytics|\bga4\b"),
    Skill("Social media", "Marketing & design", r"social[- ]media"),
    Skill("Figma", "Marketing & design", r"\bfigma\b"),
    Skill(
        "Adobe Creative Cloud",
        "Marketing & design",
        r"\badobe\b|\bphotoshop\b|\bindesign\b",
        exact=r"\bIllustrator\b",
    ),
    # engineering
    Skill(
        "CAD",
        "Engineering",
        r"\bcad\b|\bauto ?cad\b|\bsolidworks\b|\bcatia\b|\bsiemens nx\b|\brevit\b",
    ),
    Skill("BIM", "Engineering", r"\bbim\b|building information model"),
    Skill("HOAI", "Engineering", r"\bhoai\b"),
    # methods
    Skill(
        "Project management",
        "Methods",
        r"projektmanagement|projektleitung|project management|\bprince2\b",
    ),
    Skill(
        "Agile / Scrum",
        "Methods",
        r"\bscrum\b|\bkanban\b|\bagile[nrs]? (?:method|projekt|software|entwicklung|develop|arbeits|umfeld|work)",
    ),
    Skill("Bookkeeping", "Methods", r"buchhaltung|buchführung|\bbookkeeping\b|\baccounting\b"),
    Skill("IFRS / HGB", "Methods", r"\bifrs\b|\bhgb\b"),
    Skill("GDPR", "Methods", r"\bdsgvo\b|\bgdpr\b"),
    # languages and other
    Skill(
        "English",
        "Languages",
        r"\benglisch|\benglish\b",
        ignore=r"english version|englische version|english below",
    ),
    Skill(
        "German (stated)",
        "Languages",
        r"\bdeutschkenntnis|\bdeutsch(?:e)? (?:in wort|sprachkenntnis)|\bdeutsch-? und englisch"
        r"|\b(?:fließend(?:es)?|verhandlungssicher(?:es)?|gute[ns]?) deutsch\b|\bfluent (?:in )?german\b|\bgerman (?:language )?skills",
    ),
    Skill("French", "Languages", r"\bfranzösisch|\bfrench\b"),
    Skill(
        "Driving licence",
        "Other",
        r"führerschein|fahrerlaubnis|driving licen[cs]e|driver'?s licen[cs]e",
        ignore=r"kein(?:en)? (?:führerschein|fahrerlaubnis)|führerschein (?:ist )?nicht (?:erforderlich|notwendig)",
    ),
]
GROUP_OF = {s.name: s.group for s in SKILLS}
