# Dataview Queries

```dataview
TABLE prestige_score, prestige_level
FROM ""
WHERE file.name = "01_Prestige_Leaderboard"
SORT prestige_score DESC
```

```dataview
LIST
FROM ""
WHERE contains(file.name, "Evolution")
```
