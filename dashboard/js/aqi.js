(function (global) {
  const PM25 = [
    [0.0, 12.0, 0, 50],
    [12.1, 35.4, 51, 100],
    [35.5, 55.4, 101, 150],
    [55.5, 150.4, 151, 200],
    [150.5, 250.4, 201, 300],
    [250.5, 350.4, 301, 400],
    [350.5, 500.4, 401, 500],
  ];
  const PM10 = [
    [0, 54, 0, 50],
    [55, 154, 51, 100],
    [155, 254, 101, 150],
    [255, 354, 151, 200],
    [355, 424, 201, 300],
    [425, 504, 301, 400],
    [505, 604, 401, 500],
  ];

  function linearAqi(conc, table) {
    const value = Math.max(0, conc);
    for (const [cLow, cHigh, iLow, iHigh] of table) {
      if (value >= cLow && value <= cHigh) {
        return Math.round(((iHigh - iLow) / (cHigh - cLow)) * (value - cLow) + iLow);
      }
    }
    return 500;
  }

  function category(aqi) {
    if (aqi <= 50) return { label: "Good", slug: "good" };
    if (aqi <= 100) return { label: "Moderate", slug: "moderate" };
    if (aqi <= 150) return { label: "Unhealthy for Sensitive Groups", slug: "usg" };
    if (aqi <= 200) return { label: "Unhealthy", slug: "unhealthy" };
    if (aqi <= 300) return { label: "Very Unhealthy", slug: "very-unhealthy" };
    return { label: "Hazardous", slug: "hazardous" };
  }

  function composite(pm25, pm10) {
    const pm25Aqi = linearAqi(Math.floor(pm25 * 10) / 10, PM25);
    const pm10Aqi = linearAqi(Math.floor(pm10), PM10);
    const aqi = Math.max(pm25Aqi, pm10Aqi);
    return { aqi, ...category(aqi), pm25_aqi: pm25Aqi, pm10_aqi: pm10Aqi };
  }

  global.BreatheAQI = { composite, category };
})(window);
