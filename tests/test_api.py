from pathlib import Path
import unittest
from fastapi.testclient import TestClient
from stocklens.server import app

class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.client=TestClient(app)
    def test_dashboard_served(self):
        response=self.client.get("/")
        self.assertEqual(response.status_code,200)
        self.assertIn("StockLens",response.text)
        self.assertEqual(self.client.get("/app.js").status_code,200)
        self.assertEqual(self.client.get("/styles.css").status_code,200)
    def test_demo_api(self):
        r=self.client.post("/api/analysis",json={})
        self.assertEqual(r.status_code,200)
        data=r.json()
        self.assertEqual(data["data_mode"],"synthetic")
        self.assertEqual(len(data["rankings"]),8)
        self.assertEqual(len([x for x in data["rankings"] if x["weight"]>0]),4)
    def test_profile_and_holdings(self):
        r=self.client.post("/api/analysis",json={"profile":"conservative","top_n":3})
        self.assertEqual(r.status_code,200)
        self.assertEqual(len([x for x in r.json()["rankings"] if x["weight"]>0]),3)
    def test_upload(self):
        csv=(Path(__file__).resolve().parents[1]/"data/demo_prices.csv").read_text()
        r=self.client.post("/api/analysis",json={"csv_text":csv})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()["data_mode"],"user_csv")
    def test_bad_input(self):
        for body in ({"csv_text":"not,a,csv"},{"top_n":25},{"profile":"invalid"},{"benchmark":"unknown"}):
            self.assertEqual(self.client.post("/api/analysis",json=body).status_code,422)

if __name__=="__main__":unittest.main()
