using System;
using System.Linq;

namespace TatweerXR.Gitex
{
    public sealed class GitexSector
    {
        public readonly int Number;
        public readonly string Name, Asset, Label, Brief, Question;
        public string Id => "gitex-" + Number.ToString("00");
        public string Scene => "Gitex" + Number.ToString("00") + "_InspectionV8";

        public GitexSector(int number, string name, string asset, string label, string brief, string question)
        {
            Number = number; Name = name; Asset = asset; Label = label; Brief = brief; Question = question;
        }
    }

    public static class GitexCatalog
    {
        public const string ScenesPath = "Assets/TatweerXR/Gitex/Scenes/";
        public static readonly GitexSector[] Sectors = {
            new GitexSector(1, "Oil field", "WP-07", "Well pad 07", "Compare the local pointer with the remote channel.", "Does the local gauge support the control-room reading?"),
            new GitexSector(2, "Oil refinery", "P-204", "Pump P-204", "Inspect the pump joint and its base on two passes.", "What changed on the pump base between observations?"),
            new GitexSector(3, "Solar PV plant", "PV-R17", "PV row R17", "Monitoring has flagged row R17. Compare adjacent modules.", "Which module would you send the crew to inspect?"),
            new GitexSector(4, "Steam power", "ST-03", "Steam line ST-03", "Inspect the overlap on the external steam-line jacket.", "Does the apparent seam persist when viewed obliquely?"),
            new GitexSector(5, "Gas turbine", "GT-02", "Intake GT-02", "Read the local differential-pressure dial and inspect the inlet.", "What pressure and visible inlet condition did you record?"),
            new GitexSector(6, "Diesel power", "DG-03", "Generating set DG-03", "Check the local indicator and tray after the test cycle.", "Which set and tray should the shift supervisor review?"),
            new GitexSector(7, "Aluminium smelter", "POT-07", "Pot hood 07", "Observe the hood seam before and after the crane passes.", "Which edge warrants a closer inspection?"),
            new GitexSector(8, "Coastal plant exterior", "EXT-04", "Promenade marker 04", "Inspect paving on the fictional public waterfront.", "Can the facilities crew locate the paving edge from your photo?"),
            new GitexSector(9, "Airport", "AP-B04", "Apron bay B04", "Check the released bay against its ground-service storage markings.", "What should ground operations collect, and where?"),
            new GitexSector(10, "Seaport", "Q-04", "Berth fixture Q-04", "Inspect the identification and coating on the landside bollard.", "Which visible marking or coating condition needs attention?"),
            new GitexSector(11, "Desalination", "RO-02", "Train RO-02 / coupling C-02", "Verify the train gauge, then observe the coupling and floor over time.", "Which coupling and reading would you include in the maintenance ticket?"),
            new GitexSector(12, "Wastewater", "CL-02", "Clarifier CL-02", "Observe the water relative to a fixed marker and the moving bridge.", "Which basin sector should the operator check or sample?")
        };
        public static GitexSector Find(string id) => Array.Find(Sectors, s => s.Id == id);
        public static string[] Extend(string[] legacy, Func<GitexSector, string> select) => legacy.Concat(Sectors.Select(select)).ToArray();
    }
}
