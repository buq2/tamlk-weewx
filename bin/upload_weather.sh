mkdir -p /tmp/jamisaa

convert /var/www/html/weewx/wind/sixhourwindgust.png /tmp/jamisaa/HiWindSpeedHistory.gif

#~/google-cloud-sdk/bin/gsutil -h "Cache-Control:max-age=60" rsync -r /tmp/jamisaa gs://tamlk-jamisaa

~/google-cloud-sdk/bin/gsutil -h "Cache-Control:max-age=60" rsync -r /var/www/html/weewx/wind/ gs://tamlk-jamisaa
