-- Staging-only catalogue snapshot based on current public product pages.
-- Products remain inactive until owner reviews the catalogue and explicitly activates them.
begin;
insert into public.products(sku,slug,title,description,product_type,exam_category,active)
values
('APPSC-G1-G2-PRELIMS','group-1-2-prelims','APPSC Group 1 & 2 Prelims Pack','Subject-wise volumes, syllabus coverage and mock tests. Existing product page: prelims.html.','pdf','APPSC',false),
('APPSC-G2-COMPLETE','group-2-complete','APPSC Group 2 Complete Pack','Prelims pack plus monthly current affairs. Existing product page: group2-pack.html.','bundle','APPSC',false),
('APPSC-ASO-P2','aso-paper-2','APPSC ASO Paper II Course','Seven volumes, chapter learning, question bank and full mock. Existing product page: aso.html.','course','APPSC',false),
('AP-DSC-SGT','dsc-sgt-course','AP DSC SGT Complete Course','Lessons, diagrams, quizzes and exam practice. Existing product page: dsc-sgt.html.','course','DSC',false),
('APPSC-AEE','aee-course','APPSC AEE Complete Course','Technical subject modules and practice. Existing product page: aee.html.','course','APPSC',false),
('AP-MONTHLY-CA','monthly-current-affairs','Monthly Current Affairs Pack','Monthly notes, revision material, test and PDF. Existing product page: ca.html.','subscription','All AP exams',false)
on conflict (sku) do update set title=excluded.title,description=excluded.description,product_type=excluded.product_type,exam_category=excluded.exam_category;

insert into public.product_prices(product_id,amount_paise,currency,active)
select p.id,v.amount,'INR',true
from (values
('APPSC-G1-G2-PRELIMS',49900),
('APPSC-G2-COMPLETE',54900),
('APPSC-ASO-P2',29900),
('AP-DSC-SGT',49900),
('APPSC-AEE',49900),
('AP-MONTHLY-CA',2900)
) as v(sku,amount)
join public.products p on p.sku=v.sku
where not exists(select 1 from public.product_prices pp where pp.product_id=p.id and pp.active=true and pp.valid_until is null);
commit;
