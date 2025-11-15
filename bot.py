# encoding: utf-8

# import needed libraries
from traderlib import *
from logger import *
import sys
from datetime import datetime, timedelta
import pytz

import alpaca_trade_api as tradeapi
from alpaca_trade_api.rest import REST

import gvars

# check our trading account
def check_account_ok(api):
    try:
        account = api.get_account()
        if account.status != 'ACTIVE':
            lg.info('The account is not ACTIVE, aborting')
            sys.exit()
    except Exception as e:
        lg.error('Could not get account info, aborting')
        lg.info(str(e))
        sys.exit()

# close current orders
def clean_open_orders(api):

    lg.info('Cancelling all orders...')

    try:
        api.cancel_all_orders()
        lg.info('All orders cancelled')
    except Exception as e:
        lg.error('Could not cancel all orders')
        lg.error(e)
        sys.exit()

def check_asset_ok(api,ticker):
    # check whether the asset is OK for trading
        # IN: ticker
        # OUT: True if it exists and is tradable / False otherwise
    try:
        asset = api.get_asset(ticker)
        if asset.tradable:
            lg.info('Asset exists and tradable')
            return True
        else:
            lg.info('Asset exists but not tradable, exiting')
            sys.exit()
    except Exception as e:
        lg.error('Asset does not exist or something happens!')
        lg.error(e)
        sys.exit()

# execute trading bot
def main():

    api = tradeapi.REST(gvars.API_KEY, gvars.API_SECRET_KEY, gvars.API_URL, api_version='v2')

    # OUT: boolean tradingSuccess (True = success / False = failure)

    # initialize the logger (imported from logger)
    initialize_logger()

    # check our trading account
    check_account_ok(api)
    # ---- Testing code below
    #clock = api.get_clock()
    #market_start_time = datetime.now().strftime('%Y-%m-%d') + ' 10:00:00'
    #current_time = datetime.now().astimezone(pytz.timezone('America/New_York')).strftime('%Y-%m-%d %H:%M:%S')
    #print(current_time)
    #time_since_start = (datetime.strptime(current_time,"%Y-%m-%d %H:%M:%S") - datetime.strptime(market_start_time,"%Y-%m-%d %H:%M:%S")).seconds
   
    def check_clock():
        if api.get_clock().is_open:
            print("Market is open")
            #market_start_time = datetime.now().strftime('%Y-%m-%d') + ' 10:00:00'
            market_start_time = datetime.now().astimezone(pytz.timezone('America/New_York')).strftime('%Y-%m-%d')  + ' 10:00:00' # closes at 4pm
            current_time = datetime.now().astimezone(pytz.timezone('America/New_York')).strftime('%Y-%m-%d %H:%M:%S')
            if market_start_time <= current_time:
                print("Market is open and we waited long enough")
                return True
                # start the bot
            else:
                time.sleep(10)
                print("Market is open but waiting the first 30 min")
                return check_clock()
        else:
            print("Market is not open")
            time.sleep(10)
            return check_clock()
    
    #import pdb; pdb.set_trace()
    clock = check_clock()
    """
    api.get_clock().next_open.time().minute
    30
    api.get_clock().next_open.time().hour
    9
    
    api.get_clock()
    Clock({   'is_open': False,
    'next_close': '2023-04-17T16:00:00-04:00',
    'next_open': '2023-04-17T09:30:00-04:00',
    'timestamp': '2023-04-16T14:15:04.298926256-04:00'})
    
    is_market_open = api.get_clock().is_open returns true / false 
    api.get_clock().next_open.time().minute
    30
    api.get_clock().next_open.time().hour
    9
    api.get_clock().next_open.date()
    datetime.date(2023, 4, 17)

    datetime.now().date()
    datetime.date(2023, 4, 16)

    api.get_clock().next_open.date() > datetime.now().date()
    True
    
    
    can call function 
    time.localtime()
    to get time in this format
    time.struct_time(tm_year=2023, tm_mon=4, tm_mday=16, tm_hour=11, tm_min=25, tm_sec=29, tm_wday=6, tm_yday=106, tm_isdst=1)
    
    can call specific things like 
    time.localtime().tm_min
    25
    time.localtime().tm_hour
    so what i can do is
    
    if market is open
        if tm_hour < 7 and tm_min < 30
            sleep
    
    # ----- Testing code above
    """
    
    # close current orders
    clean_open_orders(api)

    # get ticker
    #ticker = input('Write the ticker you want to operate with: ')
    ticker = 'AMD'

    check_asset_ok(api,ticker)

    

    trader = Trader(ticker,api) # initialize trading bot

    while True:
        tradingSuccess = trader.run(ticker) # run trading bot library

        if not tradingSuccess:
            lg.info('Trading was not successful, locking asset')
            time.sleep(gvars.sleepTimeME)
        else:
            lg.info('Trading was successful!')
            time.sleep(gvars.sleepTimeME)

if __name__ == '__main__':
    main()
