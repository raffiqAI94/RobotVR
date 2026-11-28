using System;
using UnityEngine;

namespace TatweerXR.Showcase7
{
    [Serializable]
    public sealed class FieldStop
    {
        public string name;
        public Vector3 landing;
    }

    [Serializable]
    public sealed class Observation
    {
        public string key, label, question, hint, record;
        public string[] options;
        public int correct;
    }

    [Serializable]
    public sealed class ScenarioDefinition
    {
        public string sector, title, brief, nextScene;
        public Vector3 mapLanding;
        public FieldStop[] nodes;
        public Observation[] steps;

        public void Validate()
        {
            if (nodes == null || steps == null || steps.Length == 0 || nodes.Length != steps.Length + 1)
                throw new FormatException("A scenario needs one briefing point and one point for every observation.");
            var keys = new System.Collections.Generic.HashSet<string>();
            foreach (var step in steps)
            {
                if (string.IsNullOrWhiteSpace(step.key) || !keys.Add(step.key) ||
                    step.options == null || step.options.Length != 2 || step.correct < 0 || step.correct > 1 ||
                    string.IsNullOrWhiteSpace(step.question) || string.IsNullOrWhiteSpace(step.hint))
                    throw new FormatException("Incomplete or duplicate observation in " + title);
            }
        }
    }

    public enum VisitPhase { Briefing, Inspecting, Recorded, Debrief }

    public sealed class ScenarioSession
    {
        public ScenarioDefinition Definition { get; }
        public VisitPhase Phase { get; private set; } = VisitPhase.Briefing;
        public int Index { get; private set; }
        public int FirstTry { get; private set; }
        public int AttemptsHere { get; private set; }
        public int Corrections { get; private set; }
        public int Station => Phase == VisitPhase.Briefing || Phase == VisitPhase.Debrief ? 0 : Index + 1;
        public Observation Current => Definition.steps[Index];

        public ScenarioSession(ScenarioDefinition definition)
        {
            Definition = definition ?? throw new ArgumentNullException(nameof(definition));
            definition.Validate();
        }

        public void Begin()
        {
            if (Phase != VisitPhase.Briefing && Phase != VisitPhase.Debrief) return;
            Index = FirstTry = AttemptsHere = Corrections = 0;
            Phase = VisitPhase.Inspecting;
        }

        public bool Observe(int answer)
        {
            if (Phase != VisitPhase.Inspecting || answer < 0 || answer >= Current.options.Length) return false;
            AttemptsHere++;
            if (answer != Current.correct) { Corrections++; return false; }
            if (AttemptsHere == 1) FirstTry++;
            Phase = VisitPhase.Recorded;
            return true;
        }

        public void Continue()
        {
            if (Phase != VisitPhase.Recorded) return;
            if (Index + 1 == Definition.steps.Length) { Phase = VisitPhase.Debrief; return; }
            Index++;
            AttemptsHere = 0;
            Phase = VisitPhase.Inspecting;
        }
    }
}
