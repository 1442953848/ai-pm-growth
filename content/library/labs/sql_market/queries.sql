-- 1. 岗位总数
SELECT COUNT(*) AS job_count FROM jobs;

-- 2. 按岗位类型统计数量和平均薪资
SELECT role_type, COUNT(*) AS jobs,
       ROUND(AVG((salary_low + salary_high) / 2.0), 1) AS avg_mid_salary
FROM jobs GROUP BY role_type ORDER BY jobs DESC;

-- 3. 技能出现频次
SELECT s.name AS skill, COUNT(*) AS job_count
FROM skills s JOIN job_skills js ON js.skill_id = s.skill_id
GROUP BY s.name ORDER BY job_count DESC, skill;

-- 4. 同时要求 RAG 和 SQL 的岗位
SELECT j.company, j.title
FROM jobs j
JOIN job_skills js1 ON js1.job_id = j.job_id
JOIN skills s1 ON s1.skill_id = js1.skill_id
JOIN job_skills js2 ON js2.job_id = j.job_id
JOIN skills s2 ON s2.skill_id = js2.skill_id
WHERE s1.name = 'RAG' AND s2.name = 'SQL';

-- 5. 薪资下限不低于 18K 的岗位
SELECT company, title, salary_low, salary_high
FROM jobs WHERE salary_low >= 18 ORDER BY salary_low DESC;

-- 6. AI 产品岗位的平均薪资
SELECT ROUND(AVG((salary_low + salary_high) / 2.0), 1) AS avg_mid_salary
FROM jobs WHERE role_type = 'AI产品';

-- 7. 每个岗位的技能数量
SELECT j.title, COUNT(js.skill_id) AS skill_count
FROM jobs j LEFT JOIN job_skills js ON js.job_id = j.job_id
GROUP BY j.job_id ORDER BY skill_count DESC, j.title;

-- 8. 技能覆盖率：出现于多少个岗位
SELECT s.name, COUNT(js.job_id) * 100.0 /
       (SELECT COUNT(*) FROM jobs) AS job_coverage_percent
FROM skills s LEFT JOIN job_skills js ON js.skill_id = s.skill_id
GROUP BY s.skill_id ORDER BY job_coverage_percent DESC;

-- 9. 数据产品的技能清单
SELECT DISTINCT s.name
FROM jobs j
JOIN job_skills js ON js.job_id = j.job_id
JOIN skills s ON s.skill_id = js.skill_id
WHERE j.role_type = '数据产品' ORDER BY s.name;

-- 10. 样本薪资区间与局限
SELECT MIN(salary_low) AS min_low, MAX(salary_high) AS max_high,
       COUNT(*) AS sample_size FROM jobs;
