"""
Wind gust prediction extension for WeeWX
Calculates linear regression from last 30 minutes and predicts next 30 minutes
"""

import time
from weewx.cheetahgenerator import SearchList
from weewx.units import ValueTuple, ValueHelper
import weewx.units

class WindPredictor(SearchList):
    def __init__(self, generator):
        SearchList.__init__(self, generator)
        
    def get_extension_list(self, timespan, db_lookup):
        """Calculate wind gust prediction based on linear regression"""
        
        # Get current time
        current_time = timespan.stop
        
        # Get data from last 30 minutes (1800 seconds)
        start_time = current_time - 1800
        
        # Query database for wind gust values in the last 30 minutes
        result = []
        try:
            # Get interpolated data points every 5 minutes for better regression
            for minutes_ago in range(30, -5, -5):  # 30, 25, 20, 15, 10, 5, 0 minutes ago
                query_time = current_time - (minutes_ago * 60)
                record = db_lookup(data_binding='wx_binding', 
                                 as_of=query_time, 
                                 max_delta=300)  # Allow 5 minute tolerance
                
                if record and record.get('windGust') is not None:
                    # Store time offset and wind gust value
                    time_offset = (query_time - start_time) / 60.0  # Convert to minutes
                    wind_value = record['windGust']
                    result.append((time_offset, wind_value))
            
            # Need at least 3 points for meaningful regression
            if len(result) < 3:
                prediction_value = None
                trend = "insufficient_data"
                confidence = 0
            else:
                # Calculate linear regression
                n = len(result)
                sum_x = sum(x for x, y in result)
                sum_y = sum(y for x, y in result)
                sum_xy = sum(x * y for x, y in result)
                sum_x2 = sum(x * x for x, y in result)
                
                # Calculate slope and intercept
                if (n * sum_x2 - sum_x * sum_x) != 0:
                    slope = (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x * sum_x)
                    intercept = (sum_y - slope * sum_x) / n
                    
                    # Predict value 30 minutes into future (60 minutes from start)
                    prediction_value = intercept + slope * 60
                    
                    # Ensure prediction is not negative
                    if prediction_value < 0:
                        prediction_value = 0
                    
                    # Calculate R-squared for confidence
                    mean_y = sum_y / n
                    ss_tot = sum((y - mean_y) ** 2 for x, y in result)
                    ss_res = sum((y - (intercept + slope * x)) ** 2 for x, y in result)
                    
                    if ss_tot > 0:
                        r_squared = 1 - (ss_res / ss_tot)
                        confidence = max(0, min(100, int(r_squared * 100)))
                    else:
                        confidence = 0
                    
                    # Determine trend
                    if slope > 0.1:
                        trend = "increasing"
                    elif slope < -0.1:
                        trend = "decreasing"
                    else:
                        trend = "stable"
                else:
                    prediction_value = sum_y / n  # Use average if no slope
                    trend = "stable"
                    confidence = 50
                
                # Get current wind gust for comparison
                current_record = db_lookup(data_binding='wx_binding')
                if current_record and current_record.get('windGust') is not None:
                    current_gust = current_record['windGust']
                    
                    # Adjust prediction based on recent volatility
                    if len(result) > 3:
                        recent_values = [y for x, y in result[-3:]]
                        volatility = max(recent_values) - min(recent_values)
                        
                        # If high volatility, reduce confidence
                        if volatility > 2:  # m/s
                            confidence = int(confidence * 0.7)
                
            # Create value helpers for template
            if prediction_value is not None:
                # Convert to proper units
                value_tuple = ValueTuple(prediction_value, 'meter_per_second', 'group_speed')
                prediction = ValueHelper(value_tuple, formatter=self.generator.formatter,
                                       converter=self.generator.converter)
            else:
                prediction = ValueHelper(ValueTuple(None, 'meter_per_second', 'group_speed'),
                                       formatter=self.generator.formatter,
                                       converter=self.generator.converter)
            
            # Return search list extension
            search_list_extension = {
                'windGustPrediction': prediction,
                'windGustTrend': trend,
                'windGustConfidence': confidence
            }
            
        except Exception as e:
            # On error, return empty prediction
            search_list_extension = {
                'windGustPrediction': ValueHelper(ValueTuple(None, 'meter_per_second', 'group_speed'),
                                                formatter=self.generator.formatter,
                                                converter=self.generator.converter),
                'windGustTrend': 'error',
                'windGustConfidence': 0
            }
        
        return [search_list_extension]