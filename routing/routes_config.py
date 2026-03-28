from semantic_router import Route

# -- Route → collection mapping --
ROUTE_COLLECTION_MAP: dict[str, list[str]] = {
    "finance_route":         ["finance"],
    "engineering_route":     ["engineering"],
    "marketing_route":       ["marketing"],
    "hr_general_route":      ["general"],
    "cross_department_route": ["general", "finance", "engineering", "marketing"],
}

# -- Utterances --
FINANCE_UTTERANCES = [
    "What was the revenue in Q3?",
    "Show me the annual budget allocations",
    "What are the investor relations highlights?",
    "What is the net profit margin for FY2024?",
    "How much did we spend on vendor payments?",
    "What are the earnings per share?",
    "Show me the balance sheet summary",
    "What is the operating cash flow?",
]

ENGINEERING_UTTERANCES = [
    "How does the system architecture work?",
    "What happened during the last incident?",
    "Explain the API rate limiting",
    "How do I onboard as a new engineer?",
    "What are the SLA requirements?",
    "Show me the runbook for database failover",
]

MARKETING_UTTERANCES = [
    "How did the Q2 campaign perform?",
    "What are the brand guidelines?",
    "Who are our main competitors?",
    "What is our market share?",
    "Show me the customer acquisition report",
]

HR_GENERAL_UTTERANCES = [
    "What is the leave policy?",
    "How many days of vacation do I get?",
    "What is the code of conduct?",
    "What are the company benefits?",
    "What is the performance review process?",
]

CROSS_DEPT_UTTERANCES = [
    "Give me an overview of the company",
    "What are the key highlights across departments?",
    "Summarize the company's performance this year",
    "What should I know as a new employee?",
]

# -- Route Definitions --
finance_route = Route(name="finance_route", utterances=FINANCE_UTTERANCES)
engineering_route = Route(name="engineering_route", utterances=ENGINEERING_UTTERANCES)
marketing_route = Route(name="marketing_route", utterances=MARKETING_UTTERANCES)
hr_general_route = Route(name="hr_general_route", utterances=HR_GENERAL_UTTERANCES)
cross_dept_route = Route(name="cross_department_route", utterances=CROSS_DEPT_UTTERANCES)

ROUTES = [
    finance_route,
    engineering_route,
    marketing_route,
    hr_general_route,
    cross_dept_route
]
