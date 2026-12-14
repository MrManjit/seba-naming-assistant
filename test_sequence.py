import csv
import hashlib
import io
import unittest

from app import app


class SequenceRegressionTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def lookup(self, parameter):
        response = self.client.get("/api/lookup", query_string={"q": parameter})
        self.assertEqual(response.status_code, 200)
        return response.get_json()

    def test_sunrise_sunset_keeps_natural_order_and_reports_collision(self):
        data = self.lookup("SunriseSunsetMode")
        self.assertEqual(data["generated"], "SunSunMd")
        self.assertEqual(data["extended_sequence"]["suggestion"], "SunSunMd")
        self.assertTrue(data["collisions"])
        affected = data["collisions"][0]["words"]
        self.assertIn("Sunrise", affected)
        self.assertIn("Sunset", affected)
        self.assertIn("suggest", data["final_recommendation"]["text"].lower())

    def test_relative_humidity_phrase_is_amb_rh(self):
        data = self.lookup("AmbientRelativeHumidity")
        self.assertEqual(data["generated"], "AmbRh")
        self.assertTrue(any(row["name"] == "AmbRh" for row in data["results"]
                            if row["source"] == "Reviewed stack mapping"))

    def test_maximum_cooling_demand_does_not_move_maximum_to_end(self):
        data = self.lookup("MaximumCoolingDemand")
        self.assertEqual(data["generated"], "MaxClgDmnd")
        self.assertEqual(data["extended_sequence"]["suggestion"], "MaxClgDmnd")

    def test_examples_are_ranked_by_input_component_coverage(self):
        data = self.lookup("MaximumDemand")["extended_sequence"]
        details = data["example_details"]
        self.assertEqual(len(details), 5)
        self.assertTrue(all(item["matched_count"] >= 1 for item in details))
        represented = {
            component["word"]
            for item in details
            for component in item["matched_components"]
        }
        self.assertIn("Maximum", represented)
        self.assertIn("Demand", represented)
        counts = [item["matched_count"] for item in details]
        self.assertEqual(counts, sorted(counts, reverse=True))

    def test_filter_alarm_setpoint_is_preserved_naturally(self):
        data = self.lookup("FilterAlarmSetpoint")
        self.assertEqual(data["generated"], "FilAlmSpt")
        self.assertEqual(data["extended_sequence"]["suggestion"], "FilAlmSpt")

    def test_custom_filter_sequence_keeps_natural_order_without_evidence(self):
        data = self.lookup("CustomFilterAlarmSetpoint")
        self.assertEqual(data["generated"], "CusFilAlmSpt")
        self.assertEqual(data["extended_sequence"]["suggestion"], "CusFilAlmSpt")
        self.assertIn("Custom", [part["word"] for part in data["extended_sequence"]["unmatched"]])

    def test_four_component_sequence_preserves_prefix_and_suffix_with_pair_evidence(self):
        data = self.lookup("HighTemperatureCoolingLimit")
        self.assertEqual(data["extended_sequence"]["suggestion"], "ClgTmpHlmt")
        self.assertIn(data["extended_sequence"]["status"], {"supported", "ambiguous"})
        self.assertGreaterEqual(len(data["extended_sequence"]["examples"]), 1)

    def test_reviewed_priority_preserves_communication_alternatives(self):
        data = self.lookup("CommunicationStatus")
        names = [row["name"] for row in data["results"]
                 if row["source"] == "Reviewed stack mapping"]
        self.assertIn("CommSts", names)
        self.assertIn("ComSts", names)
        final = data["final_recommendation"]
        if final["kind"] == "reviewed_alternatives":
            self.assertEqual(set(final["alternatives"]), {"CommSts", "ComSts"})
        else:
            self.assertIn(final["name"], {"CommSts", "ComSts"})

    def test_room_and_supply_air_reviewed_names_win(self):
        room = self.lookup("RoomTemperature")
        supply = self.lookup("SupplyAirTemperature")
        self.assertEqual(room["final_recommendation"]["name"], "RmTmp")
        self.assertEqual(supply["final_recommendation"]["name"], "SaTmp")

    def test_bulk_export_still_works(self):
        response = self.client.post("/api/bulk", data={
            "parameters": "RoomTemperature\nCommunicationStatus"
        })
        self.assertEqual(response.status_code, 200)
        reader = csv.reader(io.StringIO(response.get_data(as_text=True)))
        rows = list(reader)
        self.assertEqual(rows[0], ["PhysicalParameter", "ExactNames", "GeneratedSuggestion", "Components"])
        self.assertGreaterEqual(len(rows), 3)

    def test_health_route_and_required_api_fields_remain(self):
        self.assertEqual(self.client.get("/health").get_json(), {"status": "ok"})
        data = self.lookup("CustomTemperature")
        for field in ("results", "related", "generated", "components",
                      "sequence_analysis", "extended_sequence", "final_recommendation"):
            self.assertIn(field, data)

    def test_hvac_category_stress_set(self):
        parameters = [
            "SupplyAirTemperature","ReturnAirTemperature","OutsideAirTemperature",
            "MixedAirTemperature","ExhaustAirTemperature","RoomTemperature",
            "ZoneTemperature","ChilledWaterTemperature","HotWaterTemperature",
            "SupplyWaterTemperature","ReturnWaterTemperature","CoolingDemand",
            "HeatingDemand","FanStatus","PumpStatus","ValvePosition",
            "DamperPosition","FilterStatus","FilterAlarm","FilterDifferentialPressure",
            "RoomRelativeHumidity","OutsideRelativeHumidity","SupplyAirHumidity",
            "CO2Concentration","CarbonMonoxideLevel","RoomOccupancy",
            "CoolingMode","HeatingMode","FanMode","PumpCommand",
            "CoolingEnable","HeatingEnable","AlarmEnable","AlarmReset",
            "TemperatureSetpoint","HumiditySetpoint","PressureSetpoint",
            "FlowSetpoint","FanSpeedSetpoint","ValvePositionSetpoint",
            "CoolingTemperatureHighLimit","CoolingTemperatureLowLimit",
            "SupplyAirTemperatureHighLimit","SupplyAirTemperatureLowLimit",
            "FanSpeedHighLimit","FanSpeedLowLimit","DamperPositionHighLimit",
            "ValvePositionLowLimit","RoomTemperatureHighLimit",
            "RoomTemperatureLowLimit","DemandLimitLevel","DemandLimitEnable",
            "FilterDifferentialPressureHighLimit","StaticPressureHighLimit",
            "ChilledWaterPumpStatus","HeatingPumpStatus","SupplyFanStatus",
            "ReturnFanStatus","CoolingValveCommand","HeatingValveCommand",
            "OutsideAirDamperCommand","MixedAirDamperCommand",
            "ZoneCoolingSetpoint","ZoneHeatingSetpoint","RoomCO2HighLimit",
            "RoomCO2LowLimit","PowerConsumption","RunTime","AlarmStatus",
            "CommandStatus","TestMode","ResetRequest","EnableStatus",
            "CoolingLockoutSetpoint","HeatingLockoutSetpoint",
            "DifferentialPressure","AirFlow","WaterFlow","EnergyDemand"
        ]
        for parameter in parameters:
            data = self.lookup(parameter)
            self.assertTrue(data["generated"])
            self.assertIn("extended_sequence", data)
            self.assertIn("final_recommendation", data)
            self.assertIn("suggest", data["final_recommendation"]["text"].lower())

    def test_datasets_remain_at_expected_counts_and_hashes(self):
        from pathlib import Path
        root = Path(__file__).resolve().parent / "data"
        expected = {
            "reviewed_stack.csv": (332, "81857680e30e47e2325801f9378ca8a4b1d44714ab9b2d5abf0b74e8bd53dffc"),
            "schneider.csv": (4728, "d8c1bf669f535a71e68c7f6e1e9aa747db257b32b6f4dd376271076a52e94f27"),
            "manual_low_priority.csv": (118, "98a1a56d2c5e1e41ab86f8bc94f64a87b9e0eb441254163d526694e082d060bc"),
        }
        for filename, (count, digest) in expected.items():
            with (root / filename).open(encoding="utf-8", newline="") as handle:
                self.assertEqual(sum(1 for _ in csv.DictReader(handle)), count)
            self.assertEqual(hashlib.sha256((root / filename).read_bytes()).hexdigest(), digest)


if __name__ == "__main__":
    unittest.main()
