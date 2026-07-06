#include <stdlib.h>
#include <vector>
#include <iostream>
#include <locale.h>
#include <string>
#include <stdio.h>
#include <string.h>
#include <fstream>
#include <windows.h>
#include <algorithm>
#include "eval.h"
#include <limits>
#include <tuple>
#include <map>


using namespace std;

struct XY
{
	double x, y;
	bool operator==(const XY& other) const
	{
		double raz_x, raz_y;
		if (x == INFINITY && other.x == INFINITY)
			raz_x = 0;
		else
			raz_x = fabs(x - other.x);
		if (y == INFINITY && other.y == INFINITY)
			raz_y = 0;
		else
			raz_y = fabs(y - other.y);
		return raz_x < 1e-9 && raz_y < 1e-9;
	}
	bool operator<(const XY& other) const
	{
		// Сначала сравниваем x, потом y
		if (fabs(x - other.x) < 1e-9) {
			// x равны, сравниваем y
			return y < other.y - 1e-9;
		}
		return x < other.x - 1e-9;
	}
};
int max_col=0, max_row=0;
struct Point
{
	double x, y, z;
};
struct Element
{
	int uroven;
	Point ugol[4];
};
vector<Point> Points;
vector<Point> Points_in_element;

vector<Element> Elements;
vector<vector<int>> Elements_in_element;
vector<double> Vec_Z;

struct TwoPoint
{
	Point p1, p2;
};

vector<XY> Points_in_podelem;
vector<vector<TwoPoint>> Vivod;

vector<map<XY, vector <XY>>> Graph_point;

struct Spline {
	vector<XY> points;
	bool closed = false; // флаг замкнутости
};
vector<vector<Spline>> splines;
vector<vector<Spline>> splines_rez;


double Fxy(Element elem, double x, double y);
bool Cheking_point(Point p1, Point p2, int i);
void Find_point(Point p1, Point p2, int i, bool its_x);
bool endsWithTxt(const string& str);
void Record_graph_without_dubl(XY key, XY poi, int i);
XY FindStartPoint(const map<XY, vector<XY>>& graph);
vector<XY> GetNeighbors(const map<XY, vector<XY>>& graph, const XY& point);
void RemoveEdge(map<XY, vector<XY>>& graph, const XY& from, const XY& to);
void BuildSplines(const vector<map<XY, vector<XY>>>& Graph_point, int level);
void WriteSplinesToFile(const vector<vector<Spline>>& splines, const vector<double>& Vec_Z);
double ParabolDeriv(double t_prev, double val_prev, double t_curr, double val_curr, double t_next, double val_next);
double distance(const XY& p1, const XY& p2);
double CubicHermitParam(double t, double t0, double val0, double deriv0, double t1, double val1, double deriv1);
bool hasMoreThanOneNeighbor(const std::map<XY, bool>& flag_map, const XY& node);



int max_glubina;


int main() {
	bool use_spline;
	int points_in_spline;
	setlocale(LC_ALL, "Russian");
	setlocale(LC_NUMERIC, "C");
	system("chcp 1251 > nul");
	// Ввод данных
	double x, y, z, minX, minY, maxX, maxY, const_progres;
	bool geom_flag, iso_flag;
	// Чтение карты
	ifstream Start_input("input.txt");
	if (!Start_input.is_open()) {
		// Обработка ошибки открытия файла
		return 1;
	}
	string first_str;
	bool equation_flag;
	getline(Start_input, first_str);
	equation_flag = !endsWithTxt(first_str);
	Start_input >> max_glubina;
	Start_input >> iso_flag;
	Vec_Z.clear();
	string read_string;
	if (iso_flag)
	{
		Start_input >> geom_flag >> const_progres;
	}
	while (read_string != "end")
	{
		Start_input >> read_string;
		if (read_string == "end") break;
		Vec_Z.push_back(stod(read_string));
	}
	Start_input >> use_spline >> points_in_spline;
	Start_input.close();

	ifstream Points_input;

	if (equation_flag) {
		Points_input.open("Points.txt");
	}
	else {
		Points_input.open(first_str);
	}

	if (!Points_input.is_open()) {
		cerr << "Ошибка открытия файла!" << endl;
		return 1;
	}

	Points_input >> max_col >> max_row;

	z = NAN;
	string z_str;
	double minZ, maxZ;
	minX = minY = minZ = INFINITY;
	maxX = maxY = maxZ = -INFINITY;
	if (max_col * max_row > 5000000)
		return -1;
	Points.reserve(max_col * max_row);
	int res_element = int(pow(4, max_glubina)) > 1024 ? 1024 : int(pow(4, max_glubina));
	res_element = (max_col - 1) * (max_row - 1) * res_element;
	res_element = res_element > 5000000 ? 5000000 : res_element;
	Elements.reserve(res_element);

	while (Points_input >> x >> y >> z_str) {
		if (z_str == "N") {
			// Только x и y, z пропускаем
			Points.push_back({ x, y, NAN });
		}
		else {
			z = stod(z_str);
			Points.push_back({ x, y, z });
			if (minZ == INFINITY)
				minZ = maxZ = z;
		}
		if (minX == INFINITY)
			minX = maxX = x;
		if (minY == INFINITY)
			minY = maxY = y;

		if (minX > x)minX = x;
		else if (maxX < x)maxX = x;
		if (minY > y)minY = y;
		else if (maxY < y)maxY = y;
		if (!isnan(z) && minZ > z)minZ = z;
		else if (!isnan(z) && maxZ < z)maxZ = z;
	}

	Points_input.close();

	if (iso_flag)
	{
		if (!geom_flag) {
			double shagZ = (maxZ - minZ) / (const_progres + 1);
			for (int j = 1; j <= const_progres; j++) {
				double z = minZ + j * shagZ;
				// Округляем до 5 знаков
				z = std::round(z * 100000.0) / 100000.0;
				Vec_Z.push_back(z);
			}
		}
		else {
			double coff_Z = 1 - minZ;
			double q = pow((maxZ + coff_Z) / (minZ + coff_Z), 1.0 / (const_progres + 1));
			double z = minZ + coff_Z;
			for (int i = 0; i < const_progres; i++) {
				z = (z * q);
				double z_orig = z - coff_Z;
				// Округляем до 5 знаков
				z_orig = std::round(z_orig * 100000.0) / 100000.0;
				Vec_Z.push_back(z_orig);
			}
		}
	}
	Vivod.resize(Vec_Z.size());
	Graph_point.resize(Vec_Z.size());

	// Вычисление размера стороны
	double storX = maxX - minX;
	double storY = maxY - minY;

	// Заполнение таблицы элементов
	int col, row;
	col = row = 0;
	for (int i = 0; i < Points.size(); i++)
	{
		if (col != 0 && row != 0)
		{
			// Получаем четыре точки элемента
			Point p0 = Points[i - 1];           // текущая строка, предыдущий столбец
			Point p1 = Points[i];               // текущая строка, текущий столбец
			Point p2 = Points[i - max_row - 1]; // предыдущая строка, предыдущий столбец
			Point p3 = Points[i - max_row];     // предыдущая строка, текущий столбец

			Elements.push_back({ 0, p0, p1, p2, p3 });
		}
		row++;
		if (row == max_row) {
			row = 0;
			col++;
		}
	}

	Points_in_podelem.reserve(4);
	//основной цикл обработки
	//ofstream outElem("Elements.txt");
	while (!Elements.empty()) { //пока список элементов не пуст
		/*outElem << Elements[0].uroven << " " << Elements[0].ugol[0].y << "  " << Elements[0].ugol[0].x << " " << Elements[0].ugol[1].y << ' ' << Elements[0].ugol[1].x << ' '
			<< Elements[0].ugol[2].y << " " << Elements[0].ugol[2].x << " " << Elements[0].ugol[3].y << " " << Elements[0].ugol[3].x << endl;*/


		// При не максимальной глубине Проводится проверка на необходимость углубления
		if (Elements[0].uroven < max_glubina - 1) {
			int test = 0;
			if (isnan(Elements[0].ugol[0].z) || isinf(Elements[0].ugol[0].z) ||
				isnan(Elements[0].ugol[1].z) || isinf(Elements[0].ugol[1].z) ||
				isnan(Elements[0].ugol[2].z) || isinf(Elements[0].ugol[2].z) ||
				isnan(Elements[0].ugol[3].z) || isinf(Elements[0].ugol[3].z))
				test = 1;
			// Перебираем все точки из вектора Vec_Z
			for (int i = 0; i < Vec_Z.size(); i++) {

				// Проверка пересечения по граням с помощью функции Proverka_Na_Tochku
				test += Cheking_point(Elements[0].ugol[0], Elements[0].ugol[1], i);
				test += Cheking_point(Elements[0].ugol[2], Elements[0].ugol[3], i);
				test += Cheking_point(Elements[0].ugol[0], Elements[0].ugol[2], i);
				test += Cheking_point(Elements[0].ugol[1], Elements[0].ugol[3], i);

				// Если обнаружено пересечение, прерываем цикл
				if (test != 0)  break;
			}
			// Если были пересечения, делим элемент на четыре части
			if (test != 0) {
				if (equation_flag)
				{
					// Вычисляем средние точки по x и y для деления элемента
					double sx1 = (Elements[0].ugol[1].x + Elements[0].ugol[0].x) / 2.0;
					double sx2 = (Elements[0].ugol[3].x + Elements[0].ugol[2].x) / 2.0;
					double sy1 = (Elements[0].ugol[2].y + Elements[0].ugol[0].y) / 2.0;
					double sy2 = (Elements[0].ugol[3].y + Elements[0].ugol[1].y) / 2.0;
					double sx3 = (sx1 + sx2) / 2.0;
					double sy3 = (sy1 + sy2) / 2.0;

					double msx1 = (Elements[0].ugol[2].x + Elements[0].ugol[0].x) / 2.0;
					double msx2 = (Elements[0].ugol[3].x + Elements[0].ugol[1].x) / 2.0;
					double msy1 = (Elements[0].ugol[1].y + Elements[0].ugol[0].y) / 2.0;
					double msy2 = (Elements[0].ugol[3].y + Elements[0].ugol[2].y) / 2.0;

					// Исходные углы элемента 
					Point p00 = Elements[0].ugol[0];
					Point p02 = Elements[0].ugol[1];
					Point p20 = Elements[0].ugol[2];
					Point p22 = Elements[0].ugol[3];
					// Новые точки на гранях с помощью функции Fxy
					Point p01 = { sx1, msy1, safe_eval(first_str, sx1, msy1) };
					Point p21 = { sx2, msy2, safe_eval(first_str, sx2, msy2) };
					Point p10 = { msx1, sy1, safe_eval(first_str, msx1, sy1) };
					Point p12 = { msx2, sy2, safe_eval(first_str, msx2, sy2) };
					Point p11 = { sx3,sy3, safe_eval(first_str, sx3,sy3) };
					// Добавляем новые элементы в список для дальнейшей обработки
					Elements.push_back({ Elements[0].uroven + 1, p00, p01, p10, p11 });
					Elements.push_back({ Elements[0].uroven + 1, p01, p02, p11, p12 });
					Elements.push_back({ Elements[0].uroven + 1, p10, p11, p20, p21 });
					Elements.push_back({ Elements[0].uroven + 1, p11, p12, p21, p22 });
				}
				else
				{
					// Вычисляем средние точки по x и y для деления элемента
					double sx1 = (Elements[0].ugol[1].x + Elements[0].ugol[0].x) / 2.0;
					double sx2 = (Elements[0].ugol[3].x + Elements[0].ugol[2].x) / 2.0;
					double sy1 = (Elements[0].ugol[2].y + Elements[0].ugol[0].y) / 2.0;
					double sy2 = (Elements[0].ugol[3].y + Elements[0].ugol[1].y) / 2.0;
					double sx3 = (sx1 + sx2) / 2.0;
					double sy3 = (sy1 + sy2) / 2.0;

					double msx1 = (Elements[0].ugol[2].x + Elements[0].ugol[0].x) / 2.0;
					double msx2 = (Elements[0].ugol[3].x + Elements[0].ugol[1].x) / 2.0;
					double msy1 = (Elements[0].ugol[1].y + Elements[0].ugol[0].y) / 2.0;
					double msy2 = (Elements[0].ugol[3].y + Elements[0].ugol[2].y) / 2.0;

					// Исходные углы элемента 
					Point p00 = Elements[0].ugol[0];
					Point p02 = Elements[0].ugol[1];
					Point p20 = Elements[0].ugol[2];
					Point p22 = Elements[0].ugol[3];
					// Новые точки на гранях с помощью функции Fxy
					Point p01 = { sx1, msy1, Fxy(Elements[0], sx1, msy1) };
					Point p21 = { sx2, msy2, Fxy(Elements[0], sx2, msy2) };
					Point p10 = { msx1, sy1, Fxy(Elements[0], msx1, sy1) };
					Point p12 = { msx2, sy2, Fxy(Elements[0], msx2, sy2) };
					Point p11 = { sx3,sy3, Fxy(Elements[0], sx3,sy3) };
					// Добавляем новые элементы в список для дальнейшей обработки
					Elements.push_back({ Elements[0].uroven + 1, p00, p01, p10, p11 });
					Elements.push_back({ Elements[0].uroven + 1, p01, p02, p11, p12 });
					Elements.push_back({ Elements[0].uroven + 1, p10, p11, p20, p21 });
					Elements.push_back({ Elements[0].uroven + 1, p11, p12, p21, p22 });
				}
			}
		}
		else {
			if (isnan(Elements[0].ugol[0].z) || isinf(Elements[0].ugol[0].z) ||
				isnan(Elements[0].ugol[1].z) || isinf(Elements[0].ugol[1].z) ||
				isnan(Elements[0].ugol[2].z) || isinf(Elements[0].ugol[2].z) ||
				isnan(Elements[0].ugol[3].z) || isinf(Elements[0].ugol[3].z))
			{
				Elements.erase(Elements.begin());
				continue;
			}

			int num_point = 0;
			for (int i = 0; i < Vec_Z.size(); i++) {
				Points_in_podelem.clear();
				num_point = 0;

				if (Cheking_point(Elements[0].ugol[1], Elements[0].ugol[0], i)) {
					Find_point(Elements[0].ugol[1], Elements[0].ugol[0], i, true);
					num_point++;
				}
				if (Cheking_point(Elements[0].ugol[0], Elements[0].ugol[2], i)) {
					Find_point(Elements[0].ugol[0], Elements[0].ugol[2], i, false);
					num_point++;
				}
				if (Cheking_point(Elements[0].ugol[3], Elements[0].ugol[1], i)) {
					Find_point(Elements[0].ugol[3], Elements[0].ugol[1], i, false);
					num_point++;
				}

				if (Cheking_point(Elements[0].ugol[2], Elements[0].ugol[3], i)) {
					Find_point(Elements[0].ugol[2], Elements[0].ugol[3], i, true);
					num_point++;
				}
				
				if (num_point == 2) {
					if (!(Points_in_podelem[0] == Points_in_podelem[1])) // двойное срабатывание на угловую точку пропускаем
					{
						Record_graph_without_dubl(Points_in_podelem[0], Points_in_podelem[1], i);
						Record_graph_without_dubl(Points_in_podelem[1], Points_in_podelem[0], i);
					}
				}
				if (num_point == 3) {
					int rep = -1;
					for (int j = 0; j < 3; j++) {
						for (int jj = j + 1; jj < 3; jj++) {
							if (Points_in_podelem[j] == Points_in_podelem[jj]) {
								rep = jj;
								break;
							}
						}
						if (rep != -1) break;
					}
					if (rep != -1) // тройное срабатывание на грань == уровню рисуем грань
					{
						Points_in_podelem.erase(Points_in_podelem.begin() + rep);

						Record_graph_without_dubl(Points_in_podelem[0], Points_in_podelem[1], i);
						Record_graph_without_dubl(Points_in_podelem[1], Points_in_podelem[0], i);
					}
					else
					{
						Record_graph_without_dubl(Points_in_podelem[0], Points_in_podelem[1], i);
						Record_graph_without_dubl(Points_in_podelem[0], Points_in_podelem[2], i);

						Record_graph_without_dubl(Points_in_podelem[1], Points_in_podelem[0], i);
						Record_graph_without_dubl(Points_in_podelem[1], Points_in_podelem[2], i);

						Record_graph_without_dubl(Points_in_podelem[2], Points_in_podelem[0], i);
						Record_graph_without_dubl(Points_in_podelem[2], Points_in_podelem[1], i);
					}
				}
				if (num_point == 4) {
					int rep = -1;
					int rep2 = -1;
					for (int j = 0; j < 4; j++)
						for (int jj = j + 1; jj < 4; jj++)
							if (Points_in_podelem[j] == Points_in_podelem[jj])
								if (rep == -1)
									rep = jj;
								else
									rep2 = jj;
					if (rep != -1 && rep2 != -1) // четверное срабатывание на диагональ рисуем
					{
						XY p0 = { Elements[0].ugol[0].x, Elements[0].ugol[0].y };
						XY p1 = { Elements[0].ugol[1].x, Elements[0].ugol[1].y };
						XY p2 = { Elements[0].ugol[2].x, Elements[0].ugol[2].y };
						XY p3 = { Elements[0].ugol[3].x, Elements[0].ugol[3].y };
						
						if (fabs(Elements[0].ugol[0].z - Vec_Z[i]) < 1e-9 && fabs(Elements[0].ugol[3].z - Vec_Z[i]) < 1e-9)
						{
							Record_graph_without_dubl(p0, p3, i);
							Record_graph_without_dubl(p3, p0, i);
						}
						else
						{
							Record_graph_without_dubl(p1, p2, i);
							Record_graph_without_dubl(p2, p1, i);
						}
					}
					else if (rep != -1) // 4рное срабатывание на 3 угла рисуем галкой
					{
						int state = 0;
						for (int j = 0; j < 4; j++)
							if ((fabs(Elements[0].ugol[j].z - Vec_Z[i]) < 1e-9))
							{
								state |= (1 << j);
							}
						XY p0 = { Elements[0].ugol[0].x, Elements[0].ugol[0].y };
						XY p1 = { Elements[0].ugol[1].x, Elements[0].ugol[1].y };
						XY p2 = { Elements[0].ugol[2].x, Elements[0].ugol[2].y };
						XY p3 = { Elements[0].ugol[3].x, Elements[0].ugol[3].y };
						if (state == 7) //0111
						{
							Record_graph_without_dubl(p0, p1, i);
							Record_graph_without_dubl(p0, p2, i);

							Record_graph_without_dubl(p1, p0, i);
							Record_graph_without_dubl(p2, p0, i);
						}
						else if (state == 11) //1011
						{
							Record_graph_without_dubl(p1, p0, i);
							Record_graph_without_dubl(p1, p3, i);

							Record_graph_without_dubl(p0, p1, i);
							Record_graph_without_dubl(p3, p1, i);
						}
						else if (state == 13) //1101
						{
							Record_graph_without_dubl(p2, p0, i);
							Record_graph_without_dubl(p2, p3, i);

							Record_graph_without_dubl(p0, p2, i);
							Record_graph_without_dubl(p3, p2, i);
						}
						else //(state == 14) //1110
						{
							Record_graph_without_dubl(p3, p1, i);
							Record_graph_without_dubl(p3, p2, i);

							Record_graph_without_dubl(p1, p3, i);
							Record_graph_without_dubl(p2, p3, i);
						}
					}
					else
					{
						XY p0 = { Elements[0].ugol[0].x, Elements[0].ugol[0].y };
						XY p1 = { Elements[0].ugol[1].x, Elements[0].ugol[1].y };
						XY p2 = { Elements[0].ugol[2].x, Elements[0].ugol[2].y };
						XY p3 = { Elements[0].ugol[3].x, Elements[0].ugol[3].y };
						if (fabs(Elements[0].ugol[0].z - Vec_Z[i]) < 1e-9) // значение в углу без дублей только при одинаковом значении во всех углах
						{
							// Нижняя грань
							Record_graph_without_dubl(p0, p1, i);
							Record_graph_without_dubl(p1, p0, i);

							// Левая грань
							Record_graph_without_dubl(p0, p2, i);
							Record_graph_without_dubl(p2, p0, i);

							// Правая грань
							Record_graph_without_dubl(p1, p3, i);
							Record_graph_without_dubl(p3, p1, i);

							// Верхняя грань
							Record_graph_without_dubl(p2, p3, i);
							Record_graph_without_dubl(p3, p2, i);
						}
						else
						{
							double z0 = Elements[0].ugol[0].z;
							double z1 = Elements[0].ugol[1].z;
							double z2 = Elements[0].ugol[2].z;
							double z3 = Elements[0].ugol[3].z;
							double target = Vec_Z[i];

							if (z0 < target && z3 < target && z1 > target && z2 > target)
							{
								Record_graph_without_dubl(Points_in_podelem[0], Points_in_podelem[1], i);
								Record_graph_without_dubl(Points_in_podelem[1], Points_in_podelem[0], i);

								Record_graph_without_dubl(Points_in_podelem[2], Points_in_podelem[3], i);
								Record_graph_without_dubl(Points_in_podelem[3], Points_in_podelem[2], i);
							}
							else
							{
								Record_graph_without_dubl(Points_in_podelem[0], Points_in_podelem[2], i);
								Record_graph_without_dubl(Points_in_podelem[2], Points_in_podelem[0], i);

								Record_graph_without_dubl(Points_in_podelem[1], Points_in_podelem[3], i);
								Record_graph_without_dubl(Points_in_podelem[3], Points_in_podelem[1], i);
							}
						}
					}
				}
			}
		}
		// Удаляем обработанный элемент из списка
		Elements.erase(Elements.begin());
	}

	//outElem.close();
	splines.resize(Graph_point.size());
	for (int level = 0; level < Graph_point.size(); level++) {
		if (!Graph_point[level].empty()) {
			BuildSplines(Graph_point, level);
		}
	}
	if (!use_spline)
		WriteSplinesToFile(splines, Vec_Z);
	else
	{
		vector<double> t_params;
		vector<double> dx_dt, dy_dt;
		splines_rez.resize(splines.size());
		int iii = 0;
		for (size_t i = 0; i < splines.size(); i++)
		{
			splines_rez[i].resize(splines[i].size());
			for (size_t j = 0; j < splines[i].size(); j++)
			{
				if (splines[i][j].points.size() < 3)
				{
					splines_rez[i][j].points = splines[i][j].points;
					continue;
				}

				t_params.clear();
				t_params.reserve(splines[i][j].points.size());
				t_params.push_back(0.0);

				for (size_t ii = 1; ii < splines[i][j].points.size(); ii++) {
					double dist = distance(splines[i][j].points[ii-1], splines[i][j].points[ii]);
					t_params.push_back(t_params.back() + dist);
				}

				dx_dt.clear();
				dx_dt.resize(splines[i][j].points.size());
				dy_dt.clear();
				dy_dt.resize(splines[i][j].points.size());

				for (size_t ii = 0; ii < splines[i][j].points.size(); ii++)
				{
					if (ii ==0)
					{
						// Первая точка - используем первые три точки
						dx_dt[ii] = ParabolDeriv(t_params[0], splines[i][j].points[0].x,
							t_params[1], splines[i][j].points[1].x,
							t_params[2], splines[i][j].points[2].x);
						dy_dt[ii] = ParabolDeriv(t_params[0], splines[i][j].points[0].y,
							t_params[1], splines[i][j].points[1].y,
							t_params[2], splines[i][j].points[2].y);
					}
					else if (ii == splines[i][j].points.size() - 1) {
						// Последняя точка - используем последние три точки
						int n = splines[i][j].points.size();
						dx_dt[ii] = ParabolDeriv(t_params[n - 3], splines[i][j].points[n - 3].x,
							t_params[n - 2], splines[i][j].points[n - 2].x,
							t_params[n - 1], splines[i][j].points[n - 1].x);
						dy_dt[ii] = ParabolDeriv(t_params[n - 3], splines[i][j].points[n - 3].y,
							t_params[n - 2], splines[i][j].points[n - 2].y,
							t_params[n - 1], splines[i][j].points[n - 1].y);
					}
					else {
						// Внутренние точки
						dx_dt[ii] = ParabolDeriv(t_params[ii - 1], splines[i][j].points[ii - 1].x,
							t_params[ii], splines[i][j].points[ii].x,
							t_params[ii + 1], splines[i][j].points[ii + 1].x);
						dy_dt[ii] = ParabolDeriv(t_params[ii - 1], splines[i][j].points[ii - 1].y,
							t_params[ii], splines[i][j].points[ii].y,
							t_params[ii + 1], splines[i][j].points[ii + 1].y);
					}
				}

				splines_rez.reserve(points_in_spline);
				splines_rez[i][j].closed = splines[i][j].closed;
				double step = t_params.back() / (points_in_spline + 1);

				size_t ii = 0;
				for (double t = 0; t <= t_params.back(); t += step) {
					while (ii < t_params.size() - 2 && t > t_params[ii+1]) ii++;

					double x = CubicHermitParam(t,
						t_params[ii], splines[i][j].points[ii].x, dx_dt[ii],
						t_params[ii + 1], splines[i][j].points[ii + 1].x, dx_dt[ii + 1]);
					double y = CubicHermitParam(t,
						t_params[ii], splines[i][j].points[ii].y, dy_dt[ii],
						t_params[ii + 1], splines[i][j].points[ii + 1].y, dy_dt[ii + 1]);

					splines_rez[i][j].points.push_back({ x, y });
				}
				if (!(splines_rez[i][j].points.back() == splines[i][j].points.back()))
					splines_rez[i][j].points.push_back(splines[i][j].points.back());
			}
		}

		// Запись сплайнов в файл
		WriteSplinesToFile(splines_rez, Vec_Z);
	}
}
// Функция для вычисления значения z внутри элемента по координатам x и y
double Fxy(Element elem, double x, double y) {
	double x0 = elem.ugol[0].x, y0 = elem.ugol[0].y;
	double x1 = elem.ugol[1].x, y1 = elem.ugol[1].y;
	double x2 = elem.ugol[2].x, y2 = elem.ugol[2].y;
	double x3 = elem.ugol[3].x, y3 = elem.ugol[3].y;

	// Простой вариант для прямоугольника
	if (fabs((x1 - x0) - (x3 - x2)) < 1e-10 &&
		fabs((y2 - y0) - (y3 - y1)) < 1e-10 &&
		fabs(x0 - x2) < 1e-10 && fabs(x1 - x3) < 1e-10) {
		double xi = (x - x0) / (x1 - x0);
		double eta = (y - y0) / (y2 - y0);
		return (1 - xi) * (1 - eta) * elem.ugol[0].z +
			xi * (1 - eta) * elem.ugol[1].z +
			(1 - xi) * eta * elem.ugol[2].z +
			xi * eta * elem.ugol[3].z;
	}

	// Общий случай - метод Ньютона
	double xi = 0.5, eta = 0.5;

	for (int iter = 0; iter < 20; iter++) {  // Ограничение 20 итераций
		double Fx = (1 - xi) * (1 - eta) * x0 + xi * (1 - eta) * x1 +
			(1 - xi) * eta * x2 + xi * eta * x3 - x;
		double Fy = (1 - xi) * (1 - eta) * y0 + xi * (1 - eta) * y1 +
			(1 - xi) * eta * y2 + xi * eta * y3 - y;

		// Выход при сходимости
		if (fabs(Fx) < 1e-12 && fabs(Fy) < 1e-12) break;

		double dFx_dxi = -(1 - eta) * x0 + (1 - eta) * x1 - eta * x2 + eta * x3;
		double dFx_deta = -(1 - xi) * x0 - xi * x1 + (1 - xi) * x2 + xi * x3;
		double dFy_dxi = -(1 - eta) * y0 + (1 - eta) * y1 - eta * y2 + eta * y3;
		double dFy_deta = -(1 - xi) * y0 - xi * y1 + (1 - xi) * y2 + xi * y3;

		double det = dFx_dxi * dFy_deta - dFx_deta * dFy_dxi;
		if (fabs(det) < 1e-14) break;  // Якобиан вырожден

		double dxi = (Fx * dFy_deta - Fy * dFx_deta) / det;
		double deta = (Fy * dFx_dxi - Fx * dFy_dxi) / det;

		xi -= dxi;
		eta -= deta;

		// Ограничиваем диапазон
		xi = xi < 0 ? 0 : (xi > 1 ? 1 : xi);
		eta = eta < 0 ? 0 : (eta > 1 ? 1 : eta);

		// Выход по маленькому шагу
		if (fabs(dxi) < 1e-14 && fabs(deta) < 1e-14) break;
	}

	// Билинейная интерполяция z
	return (1 - xi) * (1 - eta) * elem.ugol[0].z +
		xi * (1 - eta) * elem.ugol[1].z +
		(1 - xi) * eta * elem.ugol[2].z +
		xi * eta * elem.ugol[3].z;
}
// Функция проверки пересечения точки с линией между двумя точками на заданной глубине Vec_Z[i]
bool Cheking_point(Point p1, Point p2, int i)
{
	if ((p1.z - Vec_Z[i]) * (p2.z - Vec_Z[i]) <= 0) {
		return TRUE;
	}
	else return FALSE;
}

void Find_point(Point p1, Point p2, int i, bool its_x) {
	double value;
	if (its_x) {
		if (fabs(p2.z - p1.z) < 1e-9)
			value = p2.x;
		else
			value = ((Vec_Z[i] * (p2.x - p1.x)) - (p1.z * p2.x) + (p2.z * p1.x)) / (p2.z - p1.z);
		Points_in_podelem.push_back({ value, (p1.y+p2.y)/2});
	}
	else {
		if (fabs(p2.z - p1.z) < 1e-9)
			value = p2.y;
		else
			value = ((Vec_Z[i] * (p2.y - p1.y)) - (p1.z * p2.y) + (p2.z * p1.y)) / (p2.z - p1.z);
		Points_in_podelem.push_back({ (p1.x+p2.x)/2, value});
	}
}
void Record_graph_without_dubl(XY key, XY poi, int i)
{
	if (Graph_point[i][key].empty()) {
		Graph_point[i][key].reserve(4);
	}
	for (int j = 0; j < Graph_point[i][key].size(); j++)
	{
		if (Graph_point[i][key][j] == poi)
			return;
	}
	Graph_point[i][key].push_back(poi);
}

bool endsWithTxt(const string& str) {
	if (str.length() < 4) return false;
	return str.rfind(".txt") == str.length() - 4;
}
// поиск точки для начала обхода
XY FindStartPoint(const map<XY, vector<XY>>& graph) {
	XY priority_two = { INFINITY, INFINITY };
	XY priority_three = { INFINITY, INFINITY };

	for (const auto& pair : graph) {
		const XY& point = pair.first;
		const vector<XY>& neighbors = pair.second;

		// Пропускаем точки без соседей
		if (neighbors.empty()) continue;

		size_t neighbor_count = neighbors.size();

		if (neighbor_count == 1) {
			return point;
		}
		else if (neighbor_count == 2) {
			if (priority_two.x == INFINITY) {
				priority_two = point;
			}
		}
		else { // neighbor_count >= 3
			if (priority_three.x == INFINITY) {
				priority_three = point;
			}
		}
	}

	if (priority_two.x != INFINITY) return priority_two;
	if (priority_three.x != INFINITY) return priority_three;

	return { INFINITY, INFINITY };
}

// Получение непосещенных соседей
vector<XY> GetNeighbors(const map<XY, vector<XY>>& graph, const XY& point) {
	auto it = graph.find(point);
	if (it == graph.end()) return {};
	return it->second;
}

// Удаление ребра между двумя точками
void RemoveEdge(map<XY, vector<XY>>& graph, const XY& from, const XY& to) {
	auto it = graph.find(from);
	if (it != graph.end()) {
		auto& neighbors = it->second;
		neighbors.erase(remove(neighbors.begin(), neighbors.end(), to), neighbors.end());
	}
}

bool hasMoreThanOneNeighbor(const std::map<XY, bool>& flag_map, const XY& node) {
	auto it = flag_map.find(node);
	if (it != flag_map.end()) {
		return it->second;  // возвращаем значение флага
	}
	return false;  // если узел не найден в карте, считаем что флаг = false
}

// Функция обхода графа и построения сплайнов
void BuildSplines(const vector<map<XY, vector<XY>>>& Graph_point, int level) {


	map<XY, vector<XY>> graph = Graph_point[level];
	map<XY, bool> helper_map;

	for (const auto& pair : graph) {
		const XY& node = pair.first;
		const std::vector<XY>& neighbors = pair.second;

		helper_map[node] = (neighbors.size() > 2);
	}

	XY inf = { INFINITY, INFINITY };

	XY prev_point = { INFINITY, INFINITY };
	XY now_point = { INFINITY, INFINITY };
	
	struct chain {
		XY prev_point, now_point;
	};
	vector<chain>queue;

	queue.reserve(100); // хватит с запасом для 99% графиков
	splines[level].reserve(10); // сплайнов или мало или очень много, последний случай - плохой график
	Spline spl;
	spl.points.reserve((max_col + max_row) * 4);

	while (true)
	{
		if (now_point == inf)//поиск точки начала обхода если нет конец рекурсии
		{
			now_point = FindStartPoint(graph);
			if (now_point == inf)
				return;
		}

		spl.points.clear();
		spl.closed = false;

		if (!(prev_point == inf))
			spl.points.push_back(prev_point);

		while (true) {
			spl.points.push_back(now_point);
			RemoveEdge(graph, prev_point, now_point);
			RemoveEdge(graph, now_point, prev_point);

			auto it = graph.find(now_point);
			if (it != graph.end()) {
				vector<XY> neighbours = GetNeighbors(graph, now_point);
				if (prev_point == inf)
				{
					if (neighbours.size() == 1)
					{
						prev_point = now_point;
						now_point = neighbours[0];
						continue;
					}
					else if (neighbours.size() == 2)
					{
						prev_point = now_point;
						now_point = neighbours[0];
						continue;
					}
					else if (neighbours.size() > 2)
					{
						prev_point = now_point;
						now_point = neighbours[0];
						splines[level].push_back(spl);
						break;
					}
					else // if (neighbours.empty()) изолированная точка в теории невозможно но пусть будет
					{
						prev_point = inf;
						now_point = inf;
						break;
					}
				}
				else
				{
					if (neighbours.empty())
					{
						// Проверка на замкнутость
						if (spl.points[0] == now_point)
							spl.closed = true;

						// Завершаем текущий сплайн
						prev_point = inf;
						now_point = inf;
						splines[level].push_back(spl);
						break;
					}
					else if (neighbours.size() == 1)
					{
						if (hasMoreThanOneNeighbor(helper_map, now_point))
						{
							prev_point = now_point;
							now_point = neighbours[0];
							splines[level].push_back(spl);
							break;
						}
						else
						{
							prev_point = now_point;
							now_point = neighbours[0];
						}
					}
					else // if (neighbours.size() > 1)
					{
						prev_point = now_point;
						now_point = neighbours[0];
						splines[level].push_back(spl);
						break;
					}
				}
			}
			else break;
		}
	}
}

// Функция вывода сплайнов в файл
void WriteSplinesToFile(const vector<vector<Spline>>& splines, const vector<double>& Vec_Z) {
	ofstream out("isoline_splines.txt");
	if (!out.is_open()) {
		cerr << "Ошибка открытия файла isoline_splines.txt" << endl;
		return;
	}

	for (int level = 0; level < splines.size(); level++) {
		out << "z=" << Vec_Z[level] << endl;

		for (int s = 0; s < splines[level].size(); s++) {
			const auto& spline = splines[level][s];

			// Выводим точки сплайна
			for (const auto& point : spline.points) {
				out << point.x << " " << point.y << endl;
			}

			// Выводим информацию о замкнутости сплайна
			if (spline.closed) {
				out << "closed" << endl;
			}
			else {
				out << "open" << endl;
			}
		}

		// Пустая строка между разными уровнями Z
		if (level != splines.size() - 1) {
			out << endl;
		}
	}
	out.close();
}

double ParabolDeriv(double t_prev, double val_prev,
	double t_curr, double val_curr,
	double t_next, double val_next)
{
	double h_left = t_curr - t_prev;
	double h_right = t_next - t_curr;

	if (h_left <= 1e-12 || h_right <= 1e-12) return 0;

	double l = -h_right / (h_left * (h_left + h_right));
	double c = (h_right - h_left) / (h_left * h_right);
	double r = h_left / (h_right * (h_left + h_right));

	return val_prev * l + val_curr * c + val_next * r;
}

double distance(const XY& p1, const XY& p2) {
	double dx = p1.x - p2.x;
	double dy = p1.y - p2.y;
	return sqrt(dx * dx + dy * dy);
}

double CubicHermitParam(double t, double t0, double val0, double deriv0,
	double t1, double val1, double deriv1)
{
	double h = t1 - t0;
	if (h <= 1e-12) return val0;

	double s = (t - t0) / h;  // нормализованный параметр [0,1]

	// Базисные функции Эрмита
	double h00 = 2 * s * s * s - 3 * s * s + 1;
	double h10 = -2 * s * s * s + 3 * s * s;
	double h01 = s * s * s - 2 * s * s + s;
	double h11 = s * s * s - s * s;

	return val0 * h00 + val1 * h10 + deriv0 * (h * h01) + deriv1 * (h * h11);
}