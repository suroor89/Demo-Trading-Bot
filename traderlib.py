# encoding: utf-8

#import alpaca_trade_api as tradeapi

import sys, os, time, pytz
import tulipy as ti
import pandas as pd
import yfinance as yf
from logger import *
import gvars
# test

from datetime import datetime, timedelta
import pytz
from alpaca_trade_api.rest import REST, TimeFrame, TimeFrameUnit
from math import ceil
from enum import Enum
import time


class Trader:

    def __init__(self,ticker,api):
        lg.info('Trader initialized with ticker %s' % ticker)
        self.ticker = ticker
        self.api = api

    def is_tradable(self,ticker):
        try:
            if not ticker.tradable:
                lg.info('The ticker %s is not tradable' % ticker)
                return False
            else:
                lg.info('The ticker %s is tradable!' % ticker)
                return True
        except:
            lg.error('The ticker %s is not ansering well' % ticker)
            return False

    def get_stoploss_value(self,trend,ticker):
        try:
            zsSlowTrend = self.calculate_zScore("1m",ticker,30,-1)
            zsSlowTrendPrev = self.calculate_zScore("1m",ticker,30,-2)
            currentPrice = self.load_historical_data(ticker,"1m",period='1d').Close.values[-1] # need this in case i query previous candles
            self.currentPrice = round(float(currentPrice),2)
            if trend == "long" and (zsSlowTrendPrev > 0 and zsSlowTrend < 0):
                return self.currentPrice
            elif trend == "short" and (zsSlowTrendPrev < 0 and zsSlowTrend > 0):
                return self.currentPrice
            else:
                if trend == "long":
                    print("in get_stoploss_value else statement, should be long and stopping out")
                    print("returning price - .60c")
                    return self.currentPrice - 0.60
                else:
                    print("inside else else statement, should be short and stopping out")
                    print("returning price + .60c")
                    return self.currentPrice + 0.60
            
            #current_mean = self.calculate_mean("1m",ticker,30,-1)
            #if trend == 'long':
            #    stopLoss = current_mean - gvars.stopLossDollarAmount
            #    lg.info('Stop loss set for long at %.2f' % stopLoss)
            #    return stopLoss
            #elif trend == 'short':
            #    stopLoss = current_mean + gvars.stopLossDollarAmount
            #    lg.info('Stop loss set for short at %.2f' % stopLoss)
            #    return stopLoss
            #else:
            #    raise ValueError
        except Exception as e:
            lg.error('The trend value is not understood: %s' % str(trend))
            sys.exit()

    def get_takeprofit_value(self,entryPrice,trend):
        try:
            if trend == 'long':
                #takeProfit = entryPrice + (entryPrice * gvars.takeProfitMargin)
                takeProfit = entryPrice + gvars.takeProfitMargin
                lg.info('Take profit set for long at %.2f' % takeProfit)
                return takeProfit
            elif trend == 'short':
                takeProfit = entryPrice - gvars.takeProfitMargin
                lg.info('Take profit set for short at %.2f' % takeProfit)
                return takeProfit
            else:
                raise ValueError
        except Exception as e:
            lg.error('The trend value is not understood: %s' % str(trend))
            sys.exit()

    def load_historical_data(self,ticker,interval,period):
        # load historical stock data
            # IN: ticker, interval (aggregation), api, entries limit
            # OUT: array with stock data (OHCL)

        try:
            ticker = yf.Ticker(ticker)
            data = ticker.history(period,interval)

        except Exception as e:
            lg.error('Something happened while loading historical data')
            lg.error(e)
            sys.exit()

        return data

    def get_open_positions(self,assetId):
        # get open positions
            # IN: assetId (unique identifier)
            # OUT: boolean (True = already open, False = not open)

        # positions = ask alpaca wrapper for the list of open positions
        for position in positions:
            if position.symbol == assetId:
                return True
            else:
                return False

    def submit_order(self,type,trend,ticker,sharesQty,currentPrice,exit=False):
        # IN: order data (number of shares, order type)
        # OUT: boolean (True = order went through, False = order did not)

        lg.info('Submitting %s order for %s' % (trend,ticker))

        if trend == 'long' and not exit:
            side = 'buy'
            limitPrice = round(currentPrice + currentPrice*gvars.maxVar,2)
        elif trend == 'short' and not exit:
            side = 'sell'
            limitPrice = round(currentPrice - currentPrice*gvars.maxVar,2)
        elif trend == 'long' and exit:
            side = 'sell'
        elif trend == 'short' and exit:
            side = 'buy'
        else:
            lg.error('Trend was not understood')
            sys.exit()

        try:

            if type == 'limit':
                lg.info('Current price: %.2f // Limit price: %.2f' % (currentPrice,limitPrice))
                order = self.api.submit_order(
                    symbol=ticker,
                    qty=sharesQty,
                    side=side,
                    type=type,
                    time_in_force='gtc',
                    limit_price=limitPrice
                )

            elif type == 'market':
                lg.info('Current price: %.2f' % currentPrice)
                order = self.api.submit_order(
                    symbol=ticker,
                    qty=sharesQty,
                    side=side,
                    type=type,
                    time_in_force='gtc'
                )

            else:
                lg.error('Type of order was not undersood')
                sys.exit()

            self.orderId = order.id

            lg.info('%s order submitted correctly!' % trend)
            lg.info('%d shares %s for %s' % (sharesQty,side,ticker))
            lg.info('Client order ID: %s' % self.orderId)
            return True

        except Exception as e:
            lg.error('Something happend when submitting order')
            lg.error(e)
            sys.exit()

    def cancel_pending_order(self,ticker):
        # cancel order: cancels our order (retry)
            # IN: order id
            # OUT: boolean (True = order cancelled, False = order not cancelled)
        lg.info('Cancelling order %s for %s' % (self.orderId,ticker))
        attempt = 1

        while attempt <= gvars.maxAttemptsCPO:
            try:
                self.api.cancel_order(self.orderId)
                lg.info('Order %s cancelled correctly' % self.orderId)
                return True
            except:
                lg.info('Order could not be cancelled, retrying...')
                time.sleep(gvars.sleepTimeCPO) # wait 5 seconds and retry
                attempt += 1

        lg.error('The order could not be cancelled, cancelling all orders...')
        lg.info('Client order ID: %s' % self.orderId)
        self.api.cancel_all_orders()
        sys.exit()

    def check_position(self,ticker,doNotFind=False):
        # check whether the position exists or not
            # IN: ticker, doNotFind (means that I dont want to find)
            # OUT: boolean (True = order is there, False = order not there)
        attempt = 1
        time.sleep(gvars.sleepTimeCP)

        while attempt <= gvars.maxAttemptsCP:
            try:
                position = self.api.get_position(ticker)
                currentPrice = float(position.current_price)
                lg.info('The position was found. Current price is: %.2f' % currentPrice)
                return True
            except Exception as e:
                if doNotFind:
                    lg.info('Position not found, this is good!')
                    return False

                lg.info('Exception: %s' % e)
                lg.info('Position not found, waiting for it...')
                time.sleep(gvars.sleepTimeCP) # wait 5 seconds and retry
                attempt += 1

        lg.info('Position not found for %s, not waiting any more' % ticker)
        return False
    
    def get_current_price(self,ticker):
        # get the current price of an ticker with a position open
            # IN: ticker
            # OUT: price ($)

        attempt = 1

        while attempt <= gvars.maxAttemptsGCP:
            try:
                position = self.api.get_position(ticker)
                currentPrice = float(position.current_price)
                lg.info('The position was checked. Current price is: %.2f' % currentPrice)
                return currentPrice
            except:
                lg.info('Position not found, cannot check price, waiting for it...')
                time.sleep(gvars.sleepTimeGCP) # wait 5 seconds and retry
                attempt += 1

        lg.error('Position not found for %s, not waiting any more' % ticker)
        return False

    def get_avg_entry_price(self,ticker):
        attempt = 1
        while attempt <= gvars.maxAttemptsGAEP:
            try:
                position = self.api.get_position(ticker)
                avgEntryPrice = float(position.avg_entry_price)
                lg.info('The position was checked. Current price is: %.2f' % avgEntryPrice)
                return avgEntryPrice
            except:
                lg.info('Position not found, cannot check price, waiting for it...')
                time.sleep(gvars.sleepTimeGAEP) # wait 5 seconds and retry
                attempt += 1

        lg.error('Position not found for %s, not waiting any more' % ticker)
        return False

    def enter_position_mode(self,ticker,trend):
        # check the conditions in parallel once inside the position
        attempt = 1
        entryPrice = self.get_avg_entry_price(ticker)
        #takeProfit = self.get_takeprofit_value(entryPrice,trend)
        takeProfit = entryPrice + gvars.takeProfitMargin
        
        try:
            while True:

                stopLoss = self.get_stoploss_value(trend, ticker)
                print("stoploss came back as: ", stopLoss)
                self.currentPrice = self.get_current_price(ticker)
                print("Current price came back as: ", self.currentPrice)
                lg.info('\nstopLoss: %.2f. Current price is %.2f' % (stopLoss,self.currentPrice))
                
                sharesLeft = self.get_position_shares_left(ticker)
                print("Shares left came back as: ", sharesLeft)
                # check if take profit met
                # LONG/UP version
                # profitTargetOne
                # sharesLeft

                if (trend == 'long') and (self.currentPrice >= (entryPrice + gvars.profitTargetOne)):
                    lg.info('Take profit met at %.2f. Current price is %.2f' % ((entryPrice + gvars.profitTargetOne),self.currentPrice))
                    sharesLeft = int(sharesLeft/2)
                    print("inside Enter Position Mode, trend should be set to Long and meeting 1st profit target: ", self.currentPrice, " < current price and profit target1 > ", (entryPrice + gvars.profitTargetOne))
                    print("sending sell sahres: ", sharesLeft)
                    return True, sharesLeft
                elif (trend == 'long') and (self.currentPrice >= (entryPrice + gvars.profitTargetTwo)):
                    lg.info('Take profit met at %.2f. Current price is %.2f' % ((entryPrice + gvars.profitTargetTwo),self.currentPrice))
                    sharesLeft = int(sharesLeft/2)
                    print("inside Enter Position Mode, trend should be set to Long and meeting 2nd profit target: ", self.currentPrice, " < current price and profit target2 > ", (entryPrice + gvars.profitTargetTwo))
                    print("sending sell sahres: ", sharesLeft)
                    return True, sharesLeft
                elif (trend == 'long') and (self.currentPrice >= (entryPrice + gvars.profitTargetThree)):
                    lg.info('Take profit met at %.2f. Current price is %.2f' % ((entryPrice + gvars.profitTargetThree),self.currentPrice))
                    sharesLeft = int(sharesLeft/2)
                    print("inside Enter Position Mode, trend should be set to Long and meeting 3rd profit target: ", self.currentPrice, " < current price and profit target3 > ", (entryPrice + gvars.profitTargetThree))
                    print("sending sell sahres: ", sharesLeft)
                    return True, sharesLeft
                
                #if (trend == 'long') and (self.currentPrice >= takeProfit):
                #    lg.info('Take profit met at %.2f. Current price is %.2f' % (takeProfit,self.currentPrice))
                #    return True

                # SHORT/DOWN version
                elif (trend == 'short') and (self.currentPrice <= (entryPrice - gvars.profitTargetOne)):
                    lg.info('Take profit met at %.2f. Current price is %.2f' % ((entryPrice - gvars.profitTargetOne),self.currentPrice))
                    sharesLeft = int(sharesLeft/2)
                    print("inside Enter Position Mode, trend should be set to Short and meeting 1st profit target: ", self.currentPrice, " < current price and profit target1 > ", (entryPrice - gvars.profitTargetOne))
                    print("sending buy sahres: ", sharesLeft)
                    return True, sharesLeft
                elif (trend == 'short') and (self.currentPrice <= (entryPrice - gvars.profitTargetTwo)):
                    lg.info('Take profit met at %.2f. Current price is %.2f' % ((entryPrice - gvars.profitTargetTwo),self.currentPrice))
                    sharesLeft = int(sharesLeft/2)
                    print("inside Enter Position Mode, trend should be set to Short and meeting 2nd profit target: ", self.currentPrice, " < current price and profit target2 > ", (entryPrice - gvars.profitTargetTwo))
                    print("sending buy sahres: ", sharesLeft)
                    return True, sharesLeft
                elif (trend == 'short') and (self.currentPrice <= (entryPrice - gvars.profitTargetThree)):
                    lg.info('Take profit met at %.2f. Current price is %.2f' % ((entryPrice - gvars.profitTargetThree),self.currentPrice))
                    sharesLeft = int(sharesLeft/2)
                    print("inside Enter Position Mode, trend should be set to Short and meeting 3rd profit target: ", self.currentPrice, " < current price and profit target3 > ", (entryPrice - gvars.profitTargetThree))
                    print("sending buy sahres: ", sharesLeft)
                    return True, sharesLeft
                
            
                # SHORT/DOWN version
                #elif (trend == 'short') and (self.currentPrice <= takeProfit):
                #    lg.info('Take profit met at %.2f. Current price is %.2f' % (takeProfit,self.currentPrice))
                #    return True

                #check if stop loss is met
                # LONG/UP version
                elif (trend == 'long') and (self.currentPrice <= stopLoss):
                    lg.info('Stop loss met at %.2f. Current price is %.2f' % (stopLoss,self.currentPrice))
                    return True, round(float(sharesLeft),2)

                # SHORT/DOWN version
                elif (trend == 'short') and (self.currentPrice >= stopLoss):
                    lg.info('Stop loss met at %.2f. Current price is %.2f' % (stopLoss,self.currentPrice))
                    return True, round(float(sharesLeft),2)

                # check stoch crossing
                #elif self.check_stochastic_crossing(ticker,trend):
                #    lg.info('Stochastic curves crossed. Current price is %.2f' % self.currentPrice)
                #    return True

                # we wait
                elif attempt <= gvars.maxAttemptsEPM:
                    lg.info('Waiting inside position, attempt #%d' % attempt)
                    lg.info('Entry Price: %.2f and SL %.2f <-- %.2f --> %.2f TP Shares left %.2f' % (entryPrice,stopLoss,self.currentPrice,takeProfit, sharesLeft))
                    time.sleep(gvars.sleepTimeEPM)
                    return False, sharesLeft
                    attempt += 1

                # get out, time is out
                else:
                    lg.info('Timeout reached at enter position, too late')
                    return False

        except Exception as e:
            lg.error('Something happend at enter position function')
            lg.error(e)
            return True
   
    #-------------------------- 
    def getTrend(self,ticker,length,candle): # returns zScore
        zsFastTrend = self.calculate_zScore("1m",ticker,length,candle)
        return zsFastTrend
    
    def purp_Rain(self,ticker): # returns array of TRUE/FALSE use purple_rain[-1] to get last value
        data = self.load_historical_data(ticker,"1m",period='1d')
        #import pdb; pdb.set_trace()
        close = data.Close.values
        high = data.High.values
        low = data.Low.values
        #trueRange = ti.tr(high,low,close)
        
        volsqz = ti.sma(close, 20) + 1.5 * ti.sma(ti.tr(high, low, close), 20) > ti.sma(close, 20) + 2.0 * ti.stddev(close, 20); 
        return volsqz
    
    def calculate_zScore(self,interval,ticker,length,candle):
        data = self.load_historical_data(ticker,interval,period='1d')
        close = data.Close.values
        currentPrice = self.load_historical_data(ticker,interval,period='1d').Close.values[candle] # need this in case i query previous candles
        self.currentPrice = round(float(currentPrice),2)
        my_sma = ti.sma(close, length)[candle]
        my_stdev = ti.stddev(close, length)[candle]
        zScore = ((self.currentPrice - my_sma) / my_stdev)
        return zScore
    
    def calculate_mean(self,interval,ticker,length,candle): 
        data = self.load_historical_data(ticker,interval,period='1d')
        close = data.Close.values
        my_sma = ti.sma(close, length)[candle]
        return my_sma
    
    def get_zs_trend(self,ticker,interval,length,candle):
        lg.info('\nget_zs_trend TREND ANALYSIS entered')
        attempt = 1
        try:
            while True:
                zs_trend = self.calculate_zScore(interval,ticker,length,candle)
                print("Getting zs_trend for", interval,ticker,length,candle)
                if zs_trend > 0:
                    return 'long'
                elif zs_trend < 0:
                    return 'short'
                elif attempt <= gvars.maxAttemptsGGT:
                    attempt += 1
                    time.sleep(gvars.sleepTimeGGT * gvars.maxAttemptsGGT)
                else:
                    lg.info('Trend NOT detected at get_twoMin_zScore and timeout reached for %s' % ticker)
                    return False
        except Exception as e:
            lg.error('Something went wrong at get get_twoMin_zScore')
            lg.error(e)
            sys.exit()
            
    def get_position_shares_left(self,ticker):
        attempt = 1
        time.sleep(gvars.sleepTimeCP)
        while attempt <= gvars.maxAttemptsCP:
            try:
                position = self.api.get_position(ticker)
                sharesQuantity = float(position.qty)
                lg.info('The remaining shares are: %.2f' % sharesQuantity)
                return sharesQuantity
            except Exception as e:
                lg.info('Exception: %s' % e)
                lg.info("I was trying to get_position_shares_left and something went wrong")
                time.sleep(gvars.sleepTimeCP)
                attempt += 1
        lg.info("I am leaving get_position_shares_left")
        return False
    
    def get_last_three_min_close(self,ticker): # returns what candle to get value from -3 or -2
        currentDateAndTime = datetime.now()
        currentMinute = currentDateAndTime.minute
        data = self.load_historical_data(ticker,"1m",period='1d')
        close = data.Close.values
        if (currentMinute % 3) == 0:
            return -3
            # for 3 min before this, it would be - 3 ? 
            #closePrev = data.Close.values[-3]
            #return round(float(closePrev),2)
            #threeMinClose = currentMinute - 3
            #lg.info("its 3 min close %.2f and close is %.2f" % (threeMinClose,closePrev))
        elif ((currentMinute - 1) % 3) == 0:
            return -2
            # for 3 min before this it would be -2 - 3  
            #closePrev = data.Close.values[-2]
            #return round(float(closePrev),2)
            #threeMinClose = currentMinute - 1
            #lg.info("its 4 min close %.2f and close is %.2f" % (threeMinClose,closePrev))
        else:
            return -3
            # for 3 min before this it would be -3 - 3 ? 
            #closePrev = data.Close.values[-3]
            #return round(float(closePrev),2)
            #threeMinClose = currentMinute - 2
            #lg.info("its 5 min close %.2f and close is %.2f" % (threeMinClose,closePrev))
            
    def v_two_signal(self,ticker): # returns long/short/False
        oneMin_zScore = self.calculate_zScore("1m",ticker,10,-1)
        oneMin_zScorePrev = self.calculate_zScore("1m",ticker,10,-2)
        threeMinCandle = self.get_last_three_min_close(ticker)
        threeMin_ZScore = self.calculate_zScore("1m",ticker,30,threeMinCandle)
        #if threeMin_ZScore == -3:
        #    prevThreeMin = -6
        #elif threeMin_ZScore == -2:
        #    prevThreeMin = -5
        #else:
        #    prevThreeMin = -6
        #threeMin_ZScorePrev = self.calculate_zScore("1m",ticker,30,prevThreeMin)
        purple_rain = self.purp_Rain(ticker)
        #import pdb; pdb.set_trace()
        
        if oneMin_zScore > 0.8:
            PZS = 1
        elif oneMin_zScore < -0.8:
            PZS = -1
        else: 
            PZS = oneMin_zScore
        
        if threeMin_ZScore > 0.8:
            SZS = 1
        elif threeMin_ZScore < -0.8:
            SZS = -1
        else: 
            SZS = threeMin_ZScore
        
        if PZS == SZS and not purple_rain[-1]:
            if oneMin_zScorePrev < 0 and oneMin_zScore > 0:
                return "long"
            elif oneMin_zScorePrev > 0 and oneMin_zScore < 0:
                return "short"
            else:
                return False
        else:
            return False
        
        # take profits along the way, 
        # hold last 25% shares untill zsBO changes trend ( untill ZS 1 min 30 candle crosses 0 )
        
        #fastTrendzsValueOld = self.getTrend(ticker,10,-2)
        #slowTrendzsValue = self.getTrend(ticker,30,-1)
        #fastTrendzsValue = self.getTrend(ticker,10,-1)
        
        
        #lg.info("Purple Rain is set to: %s" % purple_rain[-1])
        #lg.info("fastTrendzsValueOld is %.2f" % fastTrendzsValueOld)
        #lg.info("slowTrendzsValue is %.2f" % slowTrendzsValue)
        #lg.info("fastTrendzsValue is %.2f" % fastTrendzsValue)
        # if 30 candle trend is long and 10 candle zScore crosses up above 0
        #if slowTrendzsValue > 0 and (fastTrendzsValueOld < 0 and fastTrendzsValue > 0) and not purple_rain[-1]:
        #    return "long"
        #elif slowTrendzsValue > 0 and (fastTrendzsValueOld < 0.8 and fastTrendzsValue > 0.8) and not purple_rain[-1]: # 2nd chance entry long
        #    return "long"
        # if 30 candle trend is short and 10 candle zScore crosses down below 0
        #elif slowTrendzsValue < 0 and (fastTrendzsValueOld > 0 and fastTrendzsValue < 0 and not purple_rain[-1]):
        #    return "short"
        #elif slowTrendzsValue < 0 and (fastTrendzsValueOld > -0.8 and fastTrendzsValue < -0.8 and not purple_rain[-1]): # 2nd chance entry short
        #    return "short"
        #else:
        #    return False
    


# not using get_zs_entry_signal
    def get_zs_entry_signal(self,ticker,interval): # zsBO crosses above or below 0 based on previous close vs close
        lg.info('\nget_zs_entry_signal TREND ANALYSIS entered')
        attempt = 1
        try:
            while True:
                zs_trend_close = self.calculate_zScore(interval,ticker,10,-1)
                lg.info("asking zs_trend_close")
                time.sleep(2)
                zs_trend_prev_close = self.calculate_zScore(interval,ticker,10,-2) # was 2
                lg.info("asking zs_trend_prev_close")
                #import pdb; pdb.set_trace()
                if (zs_trend_prev_close < 0 and zs_trend_close > 0):
                    lg.info("in the if statement zs_trend_prev_close < 0 and zs_trend_close > 0")
                    return 'long'
                elif (zs_trend_prev_close > 0 and zs_trend_close < 0):
                    lg.info("in the elif statement zs_trend_prev_close > 0 and zs_trend_close < 0")
                    return 'short'
                elif attempt <= 5:
                    attempt += 1
                    #time.sleep(gvars.sleepTimeGGT * gvars.maxAttemptsGGT)
                    time.sleep(5)
                    lg.info('attempt number:  %.2f.' % attempt)
                else:
                    lg.info('Trend NOT detected at get_zs_entry_signal and timeout reached for %s' % ticker)
                    return False
        except Exception as e:
            lg.error('Something went wrong at get get_zs_entry_signal')
            lg.error(e)
            sys.exit()
            
    def run(self,ticker):

# ---------- Signal to enter
# PDATA = get close price value for 1min 10 bars
# SDATA = get close price value for 3min 10 bars ( 1 min 30 bars )
# fastTrend_zScore = get zScore for 1min 10 bars
# slowTrend_zScore = get zScore for 3min 10 bars
# if fastTrend_zScore crosses above .8 and slowTrend_zScore crosses above .8 then long
# if fastTrend_zScore crosses below .8 and slowTrend_zScore crosses below .8 then short
# ----------------------
# next calculate one_Min_Trend_zScore for 30 bars
# one_Min_Trend_zScore = get zScore for 1min 30 bars
# if one_Min_Trend_zScore > 0 then trend = long
# if one_Min_Trend_zScore < 0 then trend = short

# if one_Min_Trend_zScore crosses above 0 then 2nd chance entry long
# if one_Min_Trend_zScore crosses below 0 then 2nd chance entry short

# 1.st find a way to calculate the close price of 3 min to use in getting zscore for 3min bar



            
        #POINT DELTA: LOOP until timeout reached (ex. 2h)
        while True: # POINT ECHO
            #three_min_close = self.get_last_three_min_close(ticker)
            # this works :) 
            # to get the close value of the last 3rd min and not the current candle close even if its 3rd min
            #print(three_min_close)
            one, two = self.enter_position_mode(ticker,"long")
            #import pdb; pdb.set_trace()
            #testingone = self.calculate_zScore("1m",ticker,30,-1)
            #shares_left = self.get_position_shares_left(ticker)
            

            #import pdb; pdb.set_trace()
            if self.check_position(self.ticker,doNotFind=True):
                lg.info('There is already an open position with that ticker! Aborting...')
                return False # aborting execution
            # POINT DELTA

            while True:
                entry_signal = self.v_two_signal(ticker)
                lg.info("Entry Signal came back as %s" % entry_signal)
                if entry_signal == "long":
                    trend = "long"
                    break
                elif entry_signal == "short":
                    trend = "short"
                    break
                else:
                    time.sleep(10)
                    continue
            
            currentPrice = self.load_historical_data(ticker,interval='5m',period='1d').Close.values[-1]
            self.currentPrice = round(float(currentPrice),2)
            sharesQty = 100
            lg.info('\nDESIRED ENTRY PRICE: %.2f' % self.currentPrice)
            # submit order (limit)
            success = self.submit_order(
                            'limit',
                            trend,
                            ticker,
                            sharesQty,
                            self.currentPrice
                            )

            # check position
            if not self.check_position(self.ticker):
                self.cancel_pending_order(self.ticker)
                continue # go back to POINT ECHO

            # enter position mode
            successfulOperation, shrsLeft = self.enter_position_mode(ticker,trend)
            shrsLeft = int(shrsLeft)
            #GET OUT
            success = self.submit_order(
                        'market',
                        trend,
                        ticker,
                        shrsLeft,
                        self.currentPrice,
                        exit = True
                        )

            while True:
                # check the position is cleared
                if not self.check_position(self.ticker,doNotFind=True):
                    break # GET OUT OF THE MAIN WHILE

                lg.info('\nWARNING! THE POSITION SHOULD BE CLOSED! Retrying...')
                time.sleep(gvars.sleepTimeCP) # wait 10 seconds

            # end of execution
            return successfulOperation

# need to update the take profit part
# have to take 50% of shares at .30c, 25% share at .40c and rest at stoploss -- this is complacated

# if slowtrend is < 0 and fastTrend crosses below -0.8 then return short
# need to make a function to calculate zss using ema = ti.ema(input, 5) input being ( zscore, 30)
# need to make a function to calculate zssDir ( stay in the trend )
