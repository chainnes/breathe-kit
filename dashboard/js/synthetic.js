(function (global) {
  function clamp(value, low, high) {
    return Math.max(low, Math.min(high, value));
  }

  function reading(location, when, jitter) {
    const hour = when.getHours() + when.getMinutes() / 60;
    const dayWave = Math.sin(((hour - 7) / 24) * 2 * Math.PI);
    const evening = Math.exp(-((hour - 19) ** 2) / 8);
    const cooking = Math.exp(-((hour - 12.5) ** 2) / 1.4);
    const commute = Math.exp(-((hour - 8) ** 2) / 2.2) + Math.exp(-((hour - 17.5) ** 2) / 2.4);
    const noise = jitter;

    let pm25;
    let pm10;
    let co2;
    let temperature;
    let humidity;
    if (location === "outdoor") {
      pm25 = 8 + 10 * commute + 6 * evening + noise;
      pm10 = pm25 * 1.7 + 6;
      co2 = 415 + 12 * dayWave;
      temperature = 14 + 8 * Math.sin(((hour - 9) / 24) * 2 * Math.PI);
      humidity = 62 - 10 * dayWave;
    } else {
      const outdoorPm = 8 + 10 * commute + 6 * evening;
      pm25 = 6 + 0.45 * outdoorPm + 18 * cooking + 3 * evening + noise;
      pm10 = pm25 * 1.45 + 4;
      const occupancy = 0.55 + 0.45 * Math.sin(((hour - 8) / 24) * 2 * Math.PI);
      co2 = 520 + 480 * occupancy + 220 * evening + 80 * cooking;
      temperature = 21.5 + 1.4 * dayWave + 0.6 * cooking;
      humidity = 46 + 6 * cooking + 3 * evening;
    }

    const sample = {
      device_id: location === "outdoor" ? "bk-outdoor-01" : "bk-indoor-01",
      name: location === "outdoor" ? "Porch node" : "Living room node",
      location,
      room: location === "outdoor" ? "porch" : "living-room",
      pm25: Number(clamp(pm25, 0.5, 400).toFixed(1)),
      pm10: Number(clamp(pm10, 1, 600).toFixed(1)),
      co2: Math.round(clamp(co2, 400, 3500)),
      temperature: Number(clamp(temperature, -10, 42).toFixed(1)),
      humidity: Number(clamp(humidity, 15, 95).toFixed(1)),
      battery: 88,
      rssi: -61,
      firmware: "dashboard-sim-0.1.0",
      synthetic: true,
      recorded_at: when.toISOString(),
    };
    const aqi = global.BreatheAQI.composite(sample.pm25, sample.pm10);
    sample.aqi = aqi.aqi;
    sample.aqi_label = aqi.label;
    sample.aqi_slug = aqi.slug;
    return sample;
  }

  function history(hours) {
    const points = [];
    const end = new Date();
    for (let i = hours * 4; i >= 0; i -= 1) {
      const when = new Date(end.getTime() - i * 15 * 60 * 1000);
      points.push(reading("indoor", when, Math.sin(i) * 0.6));
      points.push(reading("outdoor", when, Math.cos(i) * 0.5));
    }
    return points;
  }

  function evaluate(indoor, outdoor) {
    const aqi = global.BreatheAQI.composite(indoor.pm25, indoor.pm10);
    const alerts = [];
    if (indoor.pm25 > 12) {
      alerts.push({
        severity: indoor.pm25 > 35.4 ? "alert" : "watch",
        kind: "pm25",
        message: `PM2.5 is ${indoor.pm25.toFixed(1)} µg/m³.`,
      });
    }
    if (indoor.co2 >= 1000) {
      alerts.push({
        severity: indoor.co2 >= 1500 ? "alert" : "watch",
        kind: "co2",
        message: `CO2 is ${indoor.co2} ppm — room air is getting stale.`,
      });
    }
    const outdoorOk = !outdoor || global.BreatheAQI.composite(outdoor.pm25, outdoor.pm10).aqi <= 100;
    let ventilation;
    if (indoor.co2 >= 1000 && outdoorOk) {
      ventilation = {
        title: "Ventilate now",
        detail: "Indoor CO2 is elevated and outdoor air is acceptable. Open windows for 10–15 minutes.",
      };
    } else if (indoor.co2 >= 1000) {
      ventilation = {
        title: "Use filtered mechanical ventilation",
        detail: "CO2 is high and outdoor particles are elevated. Keep windows closed and filter indoor air.",
      };
    } else if (indoor.pm25 > 12 && outdoor && outdoor.pm25 > indoor.pm25) {
      ventilation = {
        title: "Seal and filter",
        detail: "Outdoor particles are higher than indoor air. Keep windows closed and run filtration.",
      };
    } else {
      ventilation = {
        title: "Air is in a healthy range",
        detail: "CO2 and particles look good. Continue normal ventilation and keep filters clean.",
      };
    }
    const filtration = {
      title: indoor.pm25 > 12 || (outdoor && outdoor.pm25 > 35.4) ? "Filtration recommended" : "Filters can stay on auto",
      detail:
        indoor.pm25 > 12
          ? "PM2.5 is above the WHO 24-hour guideline. Run a purifier, especially while sleeping."
          : "Particle levels are low. Keep the purifier on auto and inspect the kit pre-filter monthly.",
    };
    return { aqi, alerts, ventilation, filtration, status: alerts.length ? alerts[0].severity : "ok" };
  }

  function advisor(indoor, evaluation) {
    const headline = `Indoor air is ${evaluation.aqi.label.toLowerCase()} (AQI ${evaluation.aqi.aqi}).`;
    return {
      source: "offline",
      headline,
      advice: `${headline} ${evaluation.ventilation.detail} ${evaluation.filtration.detail}`,
      next_step: evaluation.ventilation.title,
    };
  }

  global.BreatheSynthetic = { reading, history, evaluate, advisor };
})(window);
