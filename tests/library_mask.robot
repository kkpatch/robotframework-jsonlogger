*** Settings ***
Library    JsonLogger    mask=password,otp
Library    odd.py

*** Test Cases ***
Uses The Names Of The Library
    ${user} =    Get User
    Log Json    ${user}    mask=$.name
    Log Json    ${user}    mask=${{['name']}}
    Log Json    ${user}    mask=False
    Run Keyword And Expect Error    *mask needs the names*    Log Json    ${user}    mask=True
