*** Settings ***
Library    JsonLogger
Library    ../examples/orders.py
Library    odd.py

*** Test Cases ***
Viewer
    ${json} =    Get Orders
    Log Json    ${json}

Titled
    ${json} =    Get Orders
    Log Json    title=A <b> & "c"    data=${json}

Masked
    ${user} =    Get User
    Log Json    ${user}    mask=password,$.name
    Should Be Equal    ${user}[password]    SECRETVAL

Odd Keys
    ${odd} =    Get Odd Keys
    Log Json    ${odd}

String Values
    ${tricky} =    Get Tricky Values
    Log Json    ${tricky}

JSON String Variable
    ${body_text} =    Set Variable    {"code": 401}
    Log Json    ${body_text}

Hostile Keys
    ${d} =    Get Hostile Keys
    Log Json    ${d}

Hostile HTML
    ${d} =    Get Hostile Html
    Log Json    ${d}    title=<img src=x onerror=window.pwned=1>    name=x"><img src=x onerror=window.pwned=1>

Long Lines
    ${long} =    Get Long Lines
    Log Json    ${long}

Large
    ${large} =    Get Orders    ${300}
    Log Json    ${large}

Not JSON
    Log Json    <h1>502</h1>
    Log Json    {"a": 1}    level=TRACE
    Run Keyword And Expect Error    *    Log Json    {}    level=ERROR
