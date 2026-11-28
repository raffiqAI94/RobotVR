import math, datetime
LAT, LON, TZ = 24.45, 54.38, 4
def solar(dt_local):
    # NOAA approximation
    dt = dt_local - datetime.timedelta(hours=TZ)
    jd = (dt - datetime.datetime(2000,1,1,12)).total_seconds()/86400 + 2451545.0
    T = (jd-2451545)/36525
    L0 = (280.46646 + T*(36000.76983+T*0.0003032))%360
    M = 357.52911 + T*(35999.05029-0.0001537*T)
    e = 0.016708634 - T*(0.000042037+0.0000001267*T)
    Mr = math.radians(M)
    C = math.sin(Mr)*(1.914602-T*(0.004817+0.000014*T)) + math.sin(2*Mr)*(0.019993-0.000101*T) + math.sin(3*Mr)*0.000289
    true_long = L0 + C
    omega = 125.04 - 1934.136*T
    lam = true_long - 0.00569 - 0.00478*math.sin(math.radians(omega))
    eps0 = 23 + (26 + (21.448 - T*(46.815 + T*(0.00059 - T*0.001813)))/60)/60
    eps = eps0 + 0.00256*math.cos(math.radians(omega))
    decl = math.degrees(math.asin(math.sin(math.radians(eps))*math.sin(math.radians(lam))))
    y = math.tan(math.radians(eps/2))**2
    L0r = math.radians(L0)
    eot = 4*math.degrees(y*math.sin(2*L0r) - 2*e*math.sin(Mr) + 4*e*y*math.sin(Mr)*math.cos(2*L0r) - 0.5*y*y*math.sin(4*L0r) - 1.25*e*e*math.sin(2*Mr))
    minutes = dt.hour*60 + dt.minute + dt.second/60
    tst = (minutes + eot + 4*LON) % 1440
    ha = tst/4 - 180
    lat = math.radians(LAT); d = math.radians(decl); h = math.radians(ha)
    cosz = math.sin(lat)*math.sin(d) + math.cos(lat)*math.cos(d)*math.cos(h)
    zen = math.degrees(math.acos(max(-1,min(1,cosz))))
    elev = 90 - zen
    az = math.degrees(math.atan2(math.sin(h), math.cos(h)*math.sin(lat) - math.tan(d)*math.cos(lat))) + 180
    return elev, az % 360
targets = {"adnoc": (35.5, 217.3), "civildefence": (28.2, 219.2), "police": (40.0, 125.0)}
for site, (te, ta) in targets.items():
    best = []
    for month in range(1,13):
        for day in (1, 8, 15, 22):
            base = datetime.datetime(2026, month, day)
            for m in range(5*60, 19*60, 2):
                dtl = base + datetime.timedelta(minutes=m)
                e, a = solar(dtl)
                err = abs(e-te) + abs(((a-ta+180)%360)-180)
                best.append((err, dtl, e, a))
    best.sort()
    print(site, te, ta)
    seen=set()
    for b in best[:40]:
        k=(b[1].month)
        if k in seen: continue
        seen.add(k)
        print('   %.2f %s elev %.1f az %.1f' % (b[0], b[1].strftime('%Y-%m-%d %H:%M'), b[2], b[3]))
