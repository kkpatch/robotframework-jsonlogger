*** Settings ***
Library    JsonLogger
Library    orders.py

*** Test Cases ***
Log A Dictionary
    ${json} =    Get Orders
    Log Json    ${json}    title=Orders
    Should Be Equal    ${json}[data][orders][0][status]    PAID

Log A JSON String
    Log Json    {"code": 401, "message": "Unauthorized", "retry": false}    name=body

Log Text That Is Not JSON
    Log Json    <h1>502 Bad Gateway</h1>
